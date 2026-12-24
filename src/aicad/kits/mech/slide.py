"""Slides and lead screws (D1 spec §4): one more motion kind for `Train` and `turns`, not a new system. `Slide` is a
part's straight-line motion over a range; `LeadScrewPair` a lead screw and its nut as a `Train` link (travel = lead x
turns; a right-hand screw turned counterclockwise about +z draws its nut toward -z). Pure Python.

    slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm), at=self.travel,
                       carried=[self.bearings, self.tube], rides=[self.rods, self.screw])
    yield mech.turns_ok(self, slide)                               # the whole range, continuous, both ends
    yield reach(self.plate.screws, at=slide.to(60 * mm))        # with the carriage raised

    lead = mech.LeadScrewPair(self.screw, self.nut)
    train = mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut)], rides=[self.rods])
    yield mech.turns_ok(self, train, over=60 * mm)                 # the nut's 60mm: 30 turns of a 2mm lead"""
import math

from aicad.checks import Moved, Roll, Shift, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern, export_target
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.tie_state import family_to, read, stood
from aicad.mechanism import LinearMotion
from aicad.core.part_fields import optional

AXES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
        "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}


def expand(items, what: str, source) -> tuple[Part, ...]:
    """Child parts, a part pattern as its instances."""
    out = []
    for item in items:
        if isinstance(item, PartPattern):
            out.extend(item.instances)
        elif isinstance(item, Part):
            out.append(item)
        else:
            raise GearError(f"{what} takes child parts or part patterns (self.bearings), got {value_text(item)}",
                            source=source)
    return tuple(out)


class Exported:
    """A1 (spec §2): a motion its assembly may export, `self.port("travel", slide)`, for a parent's checks
    (`self.x.travel`). Its direction is in the axes of the assembly holding its part (`frame`), wherever it is
    checked from: the kernel applies that assembly's placement to its `Shift`s. `port_name` is the name every refusal
    exports it under (`core.part.export_name`): a Slide's travel, a Swing's swing, a Follower's follower, a Train's
    drive. `nests`: whether its parts may sit at any depth below its `frame` (a `Linkage`'s, a `CamDrive`'s: relations
    spec §5.5), not only as its direct children."""

    motion_kind = "motion"
    port_name = "motion"
    nests = False
    # W2 (`mech.tie`): the unit a tieable motion's coordinate is in (None: it ties to nothing), the tie it follows and
    # the ties it drives; a tieable motion keeps its own
    tie_unit = None
    tie = None
    ties = ()

    @property
    def frame(self):
        """The assembly whose axes the motion's direction is in: its part's."""
        return self.part.owner

    def ports_read(self) -> tuple:
        """The ports the motion reads, which the `unused-port` lint counts used: none here (a swing's and a spin's
        axis: theirs)."""
        return ()

    def ported_parts(self) -> tuple:
        """Every part the motion names: what a motion port's assembly must hold as its own children (R1: a slide's
        drag chains too)."""
        return (*self.moving, *getattr(self, "rides", ()), *getattr(self, "chains", ()))


class Slide(Exported, LinearMotion):
    """`mech.Slide(part, along, range, *, at=None, carried=(), rides=(), chains=())` (D1 spec §4): `part` (a direct
    child) slides along `along` (`"+x"` ... `"-z"` or a direction, in the assembly's axes) over `range` (low, high),
    built at `at` (default low). `range`, `at` and every position (`to()`, a stroke's labels) are on one scale along the
    slide that you choose, not offsets from where the part is placed: `at` says where on it the part is built, and
    position p moves it p - at from there (its placement is never read). A carriage placed at x = 40mm + travel takes
    `range=(-50*mm, 130*mm), at=40*mm + travel` or, the same motion, `range=(-90*mm, 90*mm), at=travel`. `carried`
    parts move with it (bearings, a nut, a clamped tool); `rides` (rods, a rail,
    the lead screw: what it touches by design) are never swept against the moving parts. `turns(self, slide)`
    proves the whole range; `slide.to(position)` is the slide elsewhere, for `reach(..., at=)`. Only `part` and
    `carried` move: a part placed on the carriage (a clamped tool) left out of `carried` stays put at every pose, and
    a check it then fails names it ("tube does not move at carriage at 0mm; ... list it in carried="). `chains` (R1):
    `cnc.DragChain` children fixed at mid-stroke, their moving end going with the part, their bend at half
    its travel (`half`; each re-solved whole there): in `turns` against still parts, the slide's own and its
    rides, and in `to()`."""

    tie_unit = "mm"  # W2: what its coordinate is in, for `mech.tie`

    port_name = "travel"

    def __init__(self, part, along, range, *, at=None, carried=(), rides=(), chains=()):
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Slide takes a child part (self.carriage), got {value_text(part)}", source=source)
        if isinstance(along, str) and along in AXES:
            vector = AXES[along]
        elif (isinstance(along, (tuple, list)) and len(along) == 3
              and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in along)
              and any(c != 0 for c in along)):
            n = math.sqrt(sum(c * c for c in along))
            vector = tuple(c / n for c in along)
        else:
            raise GearError(f"Slide along is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got "
                            f"{value_text(along)}", source=source)
        if not isinstance(range, (tuple, list)) or len(range) != 2:
            raise GearError(f"Slide range is (low, high), two lengths, got {value_text(range)}", source=source)
        lo, hi = (require(r, "length", "Slide range", source).value for r in range)
        if not lo < hi:
            raise GearError(f"Slide range is (low, high) with low < high, got {value_text(range)}", source=source)
        self.lo, self.hi = lo, hi
        position = lo if at is None else require(at, "length", "Slide at", source).value
        self.check(position, "Slide at", source)
        self.part, self.vector, self.at = part, vector, position
        self.at_value = at  # W1: the value given (a parameter's own), so a pose is named as its -o override
        self.ties, self.tie = [], None  # W2: the ties it drives, and the one it follows (`mech.tie`)
        # a part of a sub-assembly the slide already moves (its part, or one carried) moves with
        # it as a unit: taken, once (it was refused "inside gantry, which does not export this motion")
        listed = expand(carried, "Slide carried", source)
        self.carried = tuple(c for c in listed if not _within(c, (part, *listed)))
        self.rides = expand(rides, "Slide rides", source)
        self.chains = _chains(chains, source)
        both = next((c for c in self.chains if any(c is m for m in self.moving)), None)
        if both is not None:
            raise GearError(f"Slide chains: {short_name(both)} is also the slide's part or carried, but its loop rolls "
                            f"at half the slide's travel: list it in chains= alone", source=source)
        stood(self)  # W2: its part stands at `at` as built: a tie must build it there (`mech.tie`)

    def __repr__(self) -> str:
        return f"Slide({short_name(self.part)}, {self.lo:g} to {self.hi:g}mm)"

    def kinematics(self):
        """The slide as an `aicad.mechanism.MotionKind` (`kits.mech.kinds.SlideKind`): its coordinates, bodies and
        poses, and its `turns` sweep."""
        # lazily: kinds imports mech.checks, which imports this module
        from aicad.kits.mech.kinds import SlideKind

        read(self)  # W2: a tie made after this is refused (`mech.tie`)
        return SlideKind(self)

    def outside(self, position: float, what: str) -> str | None:
        """Why `position` (mm along the slide) is refused, outside the range; None inside it."""
        if self.lo - 1e-9 <= position <= self.hi + 1e-9:
            return None
        return (f"{what} {position:g}mm lies outside its range {self.lo:g} to {self.hi:g}mm: keep to the range, or "
                f"widen it (Slide range=)")

    def check(self, position: float, what: str, source) -> None:
        """Refuse a position outside the range (`bad-gear`, as `at=`)."""
        why = self.outside(position, what)
        if why is not None:
            raise GearError(why, source=source)

    @property
    def moving(self) -> tuple[Part, ...]:
        return carrying(self.part, self.carried)

    def carries(self, part, top) -> bool:
        """Whether it moves `part`: it, or an assembly holding it below `top`, is one of its moving parts; a
        sub-assembly (`covers on=`) when it moves all of its parts (the bed's table and board moved by its own slide,
        the bed itself not), refused when it moves some of them."""
        from aicad.kits.mech.checks import _leaves

        ids = {id(p) for p in self.moving}
        p = part
        while p is not None and p is not top:
            if id(p) in ids:
                return True
            p = p.owner
        if getattr(part, "kind", None) != "assembly":
            return False
        own = {id(leaf) for leaf in _leaves(self.moving)}
        moved = [self.carries(leaf, part) or id(leaf) in own for leaf in _leaves((part,))]
        if any(moved) and not all(moved):
            raise ModelError(f"on={short_name(part)}: {short_name(self.part)}'s slide moves some of its parts and not "
                             f"others: give on= the part the corners lie on (one of {short_name(part)}'s, exported "
                             f"from it)", code="bad-check-args")
        return bool(moved) and all(moved)

    @property
    def stroke(self) -> Quantity:
        return Quantity(self.hi - self.lo, "length")

    def shift(self, position: float) -> Shift:
        """The motion from where the part is built to `position` (mm along the slide)."""
        return Shift(tuple(round((position - self.at) * c, 12) + 0.0 for c in self.vector), frame=self.frame)

    def half(self, position: float) -> Shift:
        """A drag chain's motion (R1): its bend's, half the part's, from where it is built (a chain fixed at
        mid-stroke rolls its bend at half the carriage's speed: igus), a `Roll`, which the kernel re-solves the whole
        chain at."""
        return Roll(tuple(round((position - self.at) * c / 2, 12) + 0.0 for c in self.vector), frame=self.frame)

    def label(self, position: float) -> str:
        return f"{short_name(self.part)} at {position:g}mm"

    def to(self, position) -> Moved:
        """The slide's part and carried parts at `position` (a length along the slide), for `reach(..., at=)`."""
        source = caller_source()
        p = require(position, "length", "Slide.to position", source).value
        self.check(p, "Slide.to", source)
        move, half = self.shift(p), self.half(p)
        own = Moved(self.label(p), (*((m, move) for m in self.moving), *((c, half) for c in self.chains)),
                    (self,))  # A1: held to its export
        return family_to(self, p, own, lambda m: GearError(f"Slide.to: {m}", source=source))  # W2: with its ties


def _within(p, moving) -> bool:
    """Whether part `p` lies inside one of `moving` (an assembly among them holds it, at any depth). Read through
    `_owner`, as `short_name` does: the assembly declaring the slide may be recording, and `.owner` refuses that."""
    def up(x):
        return x.owner if isinstance(x, PartPattern) else x.__dict__.get("_owner")

    owner = up(p)
    while owner is not None:
        if any(owner is m for m in moving):
            return True
        owner = up(owner)
    return False


def _chains(chains, source) -> tuple:
    """`Slide(chains=)` (R1): the drag chains whose loop the slide rolls at half its travel (`cnc.DragChain`
    children of the slide's own assembly)."""
    if not chains:
        return ()
    from aicad import flexible

    out = expand(chains if isinstance(chains, (list, tuple)) else (chains,), "Slide chains", source)
    for c in out:
        if not flexible.rolled(c):  # a body a slide rolls, re-solved where it puts it (`aicad.flexible`)
            raise GearError(f"Slide chains takes cnc.DragChain children (their loop rolls at half the slide's "
                            f"travel), got {value_text(c)}", source=source)
    return out


def _ends(supports, coupler, source) -> tuple:
    """`(supports, coupler)` of a screw pair (R1): each support an `mech.EndSupport` (a BK or FK holds it
    fixed, a BF or FF supported) or a `PillowBlock` (supported), at most two; the coupler a `Coupler` part, or None."""
    from aicad.kits.mech.catalogue.ballscrews import EndSupport
    from aicad.kits.mech.catalogue.motors import Coupler
    from aicad.kits.mech.catalogue.rotary import PillowBlock

    items = []
    for p in (supports if isinstance(supports, (list, tuple)) else (supports,)):
        p = export_target(p)
        items.extend(p.instances if isinstance(p, PartPattern) else (p,))  # a pattern, as Slide's
    items = tuple(items)
    coupler = export_target(coupler)  # A1: an export stands for its part (each a part drives names)
    for part in items:
        if not isinstance(part, (EndSupport, PillowBlock)):
            raise GearError(f"a screw pair's supports are its end supports, EndSupport(\"BK10\") and "
                            f"EndSupport(\"BF10\") (a PillowBlock is a supported end; a part pattern of them is its "
                            f"parts): supports=(self.bk, self.bf), or tuple(...) of them, got {value_text(part)}",
                            source=source)
    if len(items) > 2:
        raise GearError(f"a screw has two ends: supports=(fixed, floating), got {len(items)} supports", source=source)
    if len(items) == 2 and items[0] is items[1]:
        raise GearError("a screw pair's supports are its two ends' units, two parts: supports=(self.bk, self.bf), got "
                        "the same one twice", source=source)
    if coupler is not None and not isinstance(coupler, Coupler):
        raise GearError(f"a screw pair's coupler is its Coupler part (self.coupler), got {value_text(coupler)}",
                        source=source)
    return items, coupler


def _an(name: str) -> str:
    """`name` with its article: "an SFU1605", "a BK12", "an 8mm"."""
    return f"{'an' if name[:1] in 'AEFHILMNORSX8' else 'a'} {name}"


def _units(style: str, bore: float) -> str:
    """The catalogue's support units of `style` for a journal of `bore` (mm), as calls."""
    from aicad.kits.mech.catalogue.screw_data import END_SUPPORTS

    return " or ".join(f'EndSupport("{k}")' for k, u in END_SUPPORTS.items()
                       if u.style == style and abs(u.bore.value - bore) < 1e-9)


def _journals(spec, supports, source) -> None:
    """Batch 7 (audit I3, I4): a catalogue-machined ball screw's units fit its journals: one fixed unit (BK, FK) on
    its fixed end's bearing journal, one floating unit (BF, FF, a pillow block) on its floating journal, each by its
    bore; two floating units hold nothing along it, and it has one fixed end. A screw whose ends aicad does not know
    (a spec of your own naming none) is not read here (`drives` refuses two floating units on it)."""
    from aicad.kits.mech.catalogue.screw_data import BALL_SCREWS, FIXED_ENDS, FLOATING_ENDS

    if spec.fixed not in FIXED_ENDS or not supports or spec.fixed_end is not None or spec.floating_end is not None:
        return  # a spec of your own's journals (fixed-fixed, say) are its drawing's, not read here
    name = spec.name
    fixed = [p for p in supports if support_kind(p) == "fixed"]
    floating = [p for p in supports if support_kind(p) != "fixed"]
    journal = FIXED_ENDS[spec.fixed].bearing.value
    ends = FLOATING_ENDS.get(spec.floating) if spec.floating else None
    if len(fixed) == 2:
        far = (f"give its floating end a floating unit: self.bf = EndSupport(\"{spec.floating}\"), supports="
               f"(self.{short_name(fixed[0])}, self.bf)" if ends is not None else
               f"its far end is a plain thread (floating=None): the fixed unit alone, supports=self."
               f"{short_name(fixed[0])}")
        raise GearError(f"BallScrewPair: {short_name(fixed[0])} and {short_name(fixed[1])} are both fixed units, and "
                        f"the {name} has one fixed end (for {_an(spec.fixed)}) and one floating end "
                        f"({'for ' + _an(spec.floating) if ends is not None else 'none'}): {far}", source=source)
    if len(floating) == 2:
        raise GearError(f"BallScrewPair: {short_name(floating[0])} and {short_name(floating[1])} are both floating "
                        f"units, which hold nothing along the screw (a BF or FF floats along its axis), and the "
                        f"{name}'s fixed end takes a fixed unit: self.bk = EndSupport(\"{spec.fixed}\"), supports="
                        f"(self.bk, self.{short_name(floating[1])})", source=source)
    for p in fixed:
        bore = p.spec.bore.value
        if abs(bore - journal) > 1e-9:
            fits = [k for k, sc in BALL_SCREWS.items() if abs(FIXED_ENDS[sc.fixed].bearing.value - bore) < 1e-9]
            takes = f" ({_an(p.spec.name)} takes {' or '.join(_an(k) for k in fits)})" if fits else ""
            raise GearError(f"BallScrewPair: {short_name(p)} is {_an(p.spec.name)} (a {bore:g}mm journal), and the "
                            f"{name}'s fixed end is machined for a {journal:g}mm journal: "
                            f"{_units('fixed', journal)}{takes}", source=source)
    for p in floating:
        bore = getattr(p.spec, "bore", None)
        if ends is None:
            unit = getattr(BALL_SCREWS.get(name), "floating", None) or "BF10"
            raise GearError(f"BallScrewPair: {short_name(p)} is a floating unit, and the {name}'s far end is a plain "
                            f"thread (floating=None), which no floating unit fits: the fixed unit alone (fixed-free), "
                            f"or a screw machined for one, BallScrew(\"{name}\", ..., floating=\"{unit}\")",
                            source=source)
        if bore is not None and abs(bore.value - ends.d.value) > 1e-9:
            raise GearError(f"BallScrewPair: {short_name(p)} is {_an(p.spec.name)} (a {bore.value:g}mm journal), and "
                            f"the {name}'s floating end is machined for {_an(f'{ends.d.value:g}mm')} journal: "
                            f"{_units('supported', ends.d.value)}", source=source)


def support_kind(part) -> str:
    """"fixed" (a BK or FK unit) or "supported" (a BF or FF unit, a pillow block)."""
    spec = optional(part, "spec")
    return getattr(spec, "style", "supported") if getattr(spec, "kind", "") == "end_support" else "supported"


class LeadScrewPair:
    """`mech.LeadScrewPair(screw, nut=None, *, supports=(), coupler=None)` (D1 spec §4): a lead screw (`LeadScrew`
    part, or its spec) and its nut (`FlangeNut` or its spec, for the screw's diameter) as a `Train` link:
    `Train([(lead, self.screw, self.nut)])`. The nut travels `lead` per turn along the screw's own axis, toward −z
    for a right-hand screw turned counterclockwise about +z (`travel`). R1: `supports` (its end supports: a pillow
    block is a supported end) and `coupler` let `drives` check its critical speed, buckling and the thrust a stalled
    motor pushes into them."""

    kind = "lead"

    def __init__(self, screw, nut=None, *, supports=(), coupler=None):
        from aicad.kits.mech.catalogue.data import FlangeNutSpec, LeadScrewSpec

        source = caller_source()
        self.supports, self.coupler = _ends(supports, coupler, source)
        screw, nut = export_target(screw), export_target(nut)  # A1: through exports, as a check's parts are
        spec = screw.spec if isinstance(screw, Part) and isinstance(getattr(screw, "spec", None), LeadScrewSpec) \
            else screw
        if not isinstance(spec, LeadScrewSpec):
            raise GearError(f"LeadScrewPair screw is a LeadScrew part or a lead screw spec (parts.lead_screw("
                            f"\"Tr8x2\")), got {value_text(screw)}", source=source)
        nut_spec = nut.spec if isinstance(nut, Part) and isinstance(getattr(nut, "spec", None), FlangeNutSpec) else nut
        if nut_spec is not None:
            if not isinstance(nut_spec, FlangeNutSpec):
                raise GearError(f"LeadScrewPair nut is a FlangeNut part or its spec, got {value_text(nut)}",
                                source=source)
            if abs(nut_spec.thread_d.value - spec.d.value) > 1e-9:
                raise GearError(f"LeadScrewPair: the {nut_spec.name} nut is for a {nut_spec.thread_d.value:g}mm "
                                f"screw, the screw is {spec.name}: a nut for its diameter", source=source)
        self.screw, self.nut, self.hand = spec, nut_spec, spec.thread.hand
        self._screw_part = screw if isinstance(screw, Part) else None
        self._nut_part = nut if isinstance(nut, Part) else None

    def __repr__(self) -> str:
        return f"LeadScrewPair({self.screw.name})"

    @property
    def lead(self) -> Quantity:
        return self.screw.lead

    @property
    def screw_part(self):
        """The screw's part, when one was given (R1: what `drives` reads its length, mass and place from)."""
        return getattr(self, "_screw_part", None)

    @property
    def nut_part(self):
        """The nut's part, when one was given (audit m13: named, as the screw's is)."""
        return getattr(self, "_nut_part", None)

    @property
    def parts(self) -> tuple:
        """The parts it names (`drives` resolves each as a check's named part, A1): its screw's part, its
        nut's, its supports and its coupler, those given."""
        return tuple(p for p in (self.screw_part, self.nut_part, *self.supports, self.coupler) if p is not None)

    def travel(self, angle) -> Quantity:
        """How far the nut moves (along the screw's +z) as the screw turns `angle`."""
        a = require(angle, "angle", "LeadScrewPair.travel angle", caller_source()).value
        h = 1.0 if self.hand == "right" else -1.0
        return Quantity(round(-h * self.lead.value * a / 360.0, 12) + 0.0, "length")


class BallScrewPair(LeadScrewPair):
    """`mech.BallScrewPair(screw, nut=None, *, supports=(), coupler=None)` (R1 spec §3): a ball screw
    (`mech.BallScrew` or its spec) and its nut (`BallNut` or its spec, for its size), a `LeadScrewPair` in
    every way the kits read one (a `Train` link, `turns`, a `Slide`'s drive), with a ball screw's efficiency (Hiwin:
    about 0.9 both ways) in `drives`, and its `supports` (`EndSupport("BK10")` fixed, `EndSupport("BF10")`
    supported) and `coupler` for its speed, buckling and stall checks: `drives` refuses a ball screw with none."""

    kind = "ball"

    def __init__(self, screw, nut=None, *, supports=(), coupler=None):
        from aicad.kits.mech.catalogue.screw_data import BallNutSpec, BallScrewSpec

        source = caller_source()
        self.supports, self.coupler = _ends(supports, coupler, source)
        screw, nut = export_target(screw), export_target(nut)  # A1: through exports, as a check's parts are
        spec = screw.spec if isinstance(screw, Part) and isinstance(getattr(screw, "spec", None), BallScrewSpec) \
            else screw
        if not isinstance(spec, BallScrewSpec):
            raise GearError(f"BallScrewPair screw is a BallScrew part or a ball screw spec (parts.ball_screw("
                            f"\"SFU1204\")), got {value_text(screw)}", source=source)
        nut_spec = nut.spec if isinstance(nut, Part) and isinstance(getattr(nut, "spec", None), BallNutSpec) else nut
        if nut_spec is not None:
            if not isinstance(nut_spec, BallNutSpec):
                raise GearError(f"BallScrewPair nut is a BallNut part or its spec, got {value_text(nut)}",
                                source=source)
            if abs(nut_spec.screw_d.value - spec.d.value) > 1e-9:
                raise GearError(f"BallScrewPair: the {nut_spec.name} nut is for a {nut_spec.screw_d.value:g}mm "
                                f"screw, the screw is {spec.name}: BallNut(\"{spec.nut}\")", source=source)
            if spec.nut and nut_spec.name != spec.nut:  # (audit I8): a 1605's nut is 16mm, as a 1610's
                raise GearError(f"BallScrewPair: the {nut_spec.name} nut is for an {nut_spec.name} screw, the screw "
                                f"is {spec.name} (its lead {spec.lead}): its own nut, BallNut(\"{spec.nut}\")",
                                source=source)
        _journals(spec, self.supports, source)
        self.screw, self.nut, self.hand = spec, nut_spec, "right"
        self._screw_part = screw if isinstance(screw, Part) else None
        self._nut_part = nut if isinstance(nut, Part) else None

    def __repr__(self) -> str:
        return f"BallScrewPair({self.screw.name})"


def carrying(part, carried) -> tuple:
    """A motion's moving parts: its `part`, its `carried`, what rides on them (`Assembly.ride`: an O-ring in the
    piston's groove) and the clips on them all (W2 spec §2: a clip moves with its host, so a motion carrying the host
    carries it; a clip inside a carried sub-assembly moves with it already)."""
    from aicad.core.part import riders_on
    from aicad.cables.clips import clips_on

    moved = (part, *carried)
    moved = (*moved, *riders_on(moved))
    return (*moved, *clips_on(moved))
