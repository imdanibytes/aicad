"""`structure.stiffness_ok(point, ground, load=, within= or k=, by=[slides])` (engine spec §2.6): the deflection at
any point of a solved structure, relative to a ground part, under a stated load, as a band with its terms ranked, a
three-way verdict and the target it was judged against. Measured by `aicad.kits.structure.kernel.stiffness_measured`.

    yield structure.stiffness_ok(self.arm.end, self.base, load=20*N, within=0.05*mm)

The loop is every part on some connection path between the point's part and the ground (the blocks of the connection
graph between them): members sliced into beams (a flat plate a Ritz superelement), bought blocks rigid, screw groups,
guides, drives, play and the first mode as `aicad help stiffness` gives them. `cnc.tip_ok` is its machine-tool case:
the same loop with the cutter, the spindle's nose and the cut's peak added at the tip (`aicad.kits.cnc.tip`).

A check's words are its `Voice`: the check's name, what its point and ground are called, the accuracy line and the
reference figures it prints, the fixes it offers by kind of term. Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.checks import Declaration, Measured, check_part, declares, short_name
from aicad.core.graph import bad_check_args as _bad
from aicad.core.part import Port, export_target
from aicad.core.surroundings import HEAVY
from aicad.core.units import Quantity, force_text, require, value_text
from aicad.errors import caller_source
from aicad.mechanism import LinearMotion, motion_of
from aicad.kits.structure.holds import Load

# each kind of term's (fix, test), in a structure's words (a check's `Voice.fixes` may add its own kinds)
FIXES = {
    "bounded": ("stiffen it: a gusset, a brace, or a face-to-face joint the model reads", "a dial across the joint"),
    "joint": ("state its torque, screw_fits(..., torque=): closed below decompression it is rigid",
              "a dial across the joint"),
    "plate": ("a thicker plate, held at more screws (three or more off one line grip it at their screws), or screwed "
              "nearer the load", "a dial on the plate under a known load"),
    "torsion": ("twin beams, or a closed section", "a dial at the point under a known side load"),
    "guide": ("a stiffer preload class, a second rail, or blocks farther apart", "a dial at the carriage"),
    "drive": ("fixed–fixed supports, or a stiffer coupler", "a dial at the plate along the screw"),
    "bracket": ("a second bracket, a joining plate, or a brace", "a dial at the corner"),
    "member": ("a deeper section", "a dial on the part"),
}
ACCURACY = ("uncalibrated: lumped models like this have been 11% to 2x off measured (Røsjordet & Hovland); joints "
            "carry most of a jointed structure's compliance (up to 65-70% in Laspas' survey), so their bands carry "
            "most of it")
MODE_OMITS = ("the compliances the report omits, its feet's own give (it is held rigid at its feet: compliant feet add "
              "a whole-body bounce this does not read), the ground's own give (it is held rigid) and each part's give "
              "between its nodes (its mass carried rigidly from them)")


@dataclass(frozen=True)
class Voice:
    """A stiffness check's words: `check` its name; `point_arg`/`ground_arg` its first two arguments' names and
    `point`/`ground` what they are called in a line ("the point", "the ground"); `port_words`/`ground_words` what
    each argument is (its refusals'); `load_hint`/`load_kinds`/`targets` the load's and the target's refusals' extra
    words; `whole` what stands on its feet (the first mode's ground); `dial` the test that settles a straddle;
    `accuracy` the line printed beside every band; `reference` the reference figures' line ("" prints none);
    `mode_omits` what the first mode's model leaves out; `play_fix` what takes play out; `fixes` each kind of term's
    (fix, test)."""

    check: str = "stiffness_ok"
    point_arg: str = "point"
    point: str = "the point"
    ground_arg: str = "ground"
    ground: str = "the ground"
    port_words: str = "a frame port of a child (self.arm.end)"
    ground_words: str = "the part it is measured against: self.base"
    load_hint: str = ""
    load_kinds: str = ""
    targets: str = ""
    whole: str = "the structure"
    dial: str = "a dial at the point"
    accuracy: str = ACCURACY
    reference: str = ""
    mode_omits: str = MODE_OMITS
    play_fix: str = "take it out (a preloaded or double nut, a preloaded guide) or allow more"
    fixes: dict = field(default_factory=lambda: dict(FIXES))


GENERIC = Voice()


@dataclass(frozen=True, eq=False)
class StiffnessOk(Declaration):
    """`stiffness_ok(...)`'s declaration: `point` a frame port, `ground` the part it is measured against, `loads`
    ((label, direction (x, y, z) in the checking assembly's axes, force N), ...) applied in turn at the point and,
    equal and opposite, at the point's place carried into the ground, the target `within` (a length) or `k` (a
    stiffness), the `slides` that move the point and the ground (the poses: each at its two ends and its middle, a
    vertical one at its lowest only), or `poses` ((label, ((slide, position mm), ...)), ...) given by `at=`, and
    `torque` the tightening torque of every face-to-face joint no `screw_fits(torque=)` names. Its class's `voice`
    is its words and `end` the kernel's model of its point (`module:class`: the point on its own part; `tip_ok`'s
    adds the tool)."""

    surrounded_by = (HEAVY,)
    measured_by = Measured("aicad.kits.structure.kernel.stiffness_measured:run_stiffness_ok")
    scope = "assembly"
    voice: ClassVar[Voice] = GENERIC
    end: ClassVar[str] = "aicad.kits.structure.kernel.stiffness_loops:PointEnd"

    point: object = None
    ground: object = None
    loads: tuple = ()
    within: Quantity | None = None
    k: Quantity | None = None
    slides: tuple = ()
    poses: tuple = ()
    torque: Quantity | None = None
    load_text: str = ""

    def default_name(self) -> str:
        return f"{self.voice.check}({short_name(self.point.owner)}.{self.point.name}, {short_name(self.ground)})"

    def depends_on(self, declared: list) -> list:
        """The `screw_fits(torque=)` of the same checks(): the joints' preloads (`stiffness_loops._torques`)."""
        from aicad.hole.screw_fits import ScrewFits

        return [d for d in declared if isinstance(d, ScrewFits) and d.torque is not None]

    def facet_reads(self) -> tuple:
        """Its members' `modulus` (analysis layer §2.8: read through `backbone_reader.facet`, so an analysis that
        solves it reaches it; the check cache leaves it unkept in a run that does)."""
        return (("modulus", None),)

    @property
    def force(self) -> float:
        """The largest of its loads (N)."""
        return max(f for _, _, f in self.loads)

    @property
    def target(self) -> float:
        """Its target stiffness (N/mm): k, or the largest load over `within`."""
        return self.k.value if self.k is not None else self.force / self.within.value


def loads_of(load, source, voice: Voice = GENERIC, point=None) -> tuple[tuple, str]:
    """`load` as `((label, direction, force), ...)` and its words: a force along x, y and z in turn; a `Load` or a
    vector (x, y, z) that direction only. A `Load` is taken on `point`'s own port, three forces and no moment (`_at`):
    the loop is loaded at its point, so one elsewhere or a moment is refused, never moved there or dropped."""
    check = voice.check
    if isinstance(load, Load):
        _at(load, point, source, voice)
    if isinstance(load, Quantity) and load.dim == "force":
        f = load.value
        if not f > 0:
            raise _bad(f"{check} load is a force over 0{voice.load_hint}, got {load}", source)
        return tuple((axis, d, f) for axis, d in (("x", (1.0, 0, 0)), ("y", (0, 1.0, 0)), ("z", (0, 0, 1.0)))), \
            f"{load} along x, y and z in turn"
    vector = load.force if isinstance(load, Load) else load
    if isinstance(vector, (tuple, list)) and len(vector) == 3:
        comps = [require(c, "force", f"{check} load's components", source).value for c in vector]
        f = sum(c * c for c in comps) ** 0.5
        if not f > 0:
            raise _bad(f"{check} load: a vector of no force", source)
        return (("along it", tuple(c / f for c in comps), f),), \
            f"{force_text(Quantity(f, 'force'))} along ({', '.join(f'{c / f:.3g}' for c in comps)})"
    raise _bad(f"{check} load is a force (load=30*N, along x, y and z in turn), {voice.load_kinds}a Load or (x, y, z) "
               f"force vector (that direction only), got {value_text(load)}", source)


def _at(load: Load, point, source, voice: Voice) -> None:
    """A `Load` the check can apply as it stands: on the point's port, of three forces, with no moment."""
    check, where = voice.check, f"{short_name(load.port.owner)}.{load.port.name}"
    if point is not None and not (load.port.owner is point.owner and load.port.name == point.name):
        raise _bad(f"{check} load is a Load on {voice.point} itself: this one acts at {where}, not at {voice.point} "
                   f"{short_name(point.owner)}.{point.name}; give it on the {voice.point_arg} "
                   f"(Load({voice.point_arg}, (0*N, 10*N, 0*N))), or check {where} as the {voice.point_arg}", source)
    if load.moment is not None:
        raise _bad(f"{check} load is a force at {voice.point}: this Load carries a moment, which {check} does not "
                   f"read (its loop is loaded by a force); give the force alone (Load({where}, (0*N, 10*N, 0*N)))",
                   source)
    if not isinstance(load.force, tuple):
        raise _bad(f"{check} load takes a Load of three forces (x, y, z in the assembly's axes: Load({where}, "
                   f"(0*N, 10*N, 0*N))), got one force along its port: give its three components, or the "
                   f"force alone (load={load.force}: along x, y and z in turn)", source)


def poses_of(at, source, voice: Voice = GENERIC) -> tuple:
    """`at=` as `((label, ((slide, position mm), ...)), ...)`: a list of poses, each a slide's `to()` or a tuple of
    them (a combination: `(self.x.travel.to(150*mm), self.y.travel.to(-150*mm))`)."""
    from aicad.checks import Moved

    out = []
    for pose in (at if isinstance(at, list) else [at]):
        parts = pose if isinstance(pose, tuple) else (pose,)
        positions = []
        for item in parts:
            if not isinstance(item, Moved) or len(item.motions) != 1 or not item.moves:
                raise _bad(f"{voice.check} at= is a list of poses, each a slide's to() (self.x.travel.to(150*mm)) or "
                           f"a tuple of them, got {value_text(item)}", source)
            slide, shift = item.motions[0], item.moves[0][1]
            positions.append((slide, round(slide.at + sum(a * b for a, b in zip(shift.vector, slide.vector)), 9)))
        out.append((" and ".join(m.label for m in parts), tuple(positions)))
    return tuple(out)


def arguments(voice: Voice, point, ground, source) -> tuple:
    """`(point, ground)` checked: a frame or datum port, and the part it is measured against."""
    if not (isinstance(point, Port) and point.kind in ("frame", "datum")):
        raise _bad(f"{voice.check} {voice.point_arg} is {voice.port_words}, got {value_text(point)}", source)
    ground = check_part(export_target(ground), f"{voice.check} {voice.ground_arg} ({voice.ground_words})", source)
    return point, ground


def targets(voice: Voice, within, k, by, at, torque, source) -> tuple:
    """`(within, k, slides, poses, torque)` checked: one target, the slides that move the point and the ground (or
    poses of one's own), the tightening torque."""
    check = voice.check
    if (within is None) == (k is None):
        raise _bad(f"{check} needs one target, within= (the deflection allowed at the load) or k= (a stiffness), not "
                   f"{'both' if within is not None else 'neither'}{voice.targets}", source)
    if within is not None:
        within = require(within, "length", f"{check} within (the deflection allowed: within=0.1*mm)", source)
        if not within.value > 0:
            raise _bad(f"{check} within is a deflection over 0, got {within}", source)
    if k is not None:
        k = require(k, "stiffness", f"{check} k (a stiffness: k=0.3*N/um)", source)
        if not k.value > 0:
            raise _bad(f"{check} k is a stiffness over 0, got {k}", source)
    slides = tuple(motion_of(s, f"{check} by", source) for s in (by if isinstance(by, (list, tuple)) else [by]))
    if not all(isinstance(s, LinearMotion) for s in slides):
        raise _bad(f"{check} by is the slides that move {voice.point} and {voice.ground}, [self.x.travel, "
                   f"self.y.travel], got {value_text(by)}", source)
    poses = poses_of(at, source, voice) if at is not None else ()
    if torque is not None:
        torque = require(torque, "torque", f"{check} torque (every face-to-face joint's: torque=0.5*N*m)", source)
        if not torque.value > 0:
            raise _bad(f"{check} torque is the torque the screws are tightened to, over 0, got {torque}", source)
    return within, k, slides, poses, torque


@declares
def stiffness_ok(point, ground, *, load, within=None, k=None, by=(), at=None, torque=None,
                 name: str | None = None) -> StiffnessOk:
    """The deflection at `point` (a child's frame port: `self.arm.end`) relative to `ground` (the part it is measured
    against: a base, a bench, a frame) under `load`, through the structure between them (engine spec §2.6). The
    force acts at the point and, equal and opposite, at the point's place carried into the ground, so the loop between
    them is what is checked, wherever the structure stands. `load` a force (along the checking assembly's x, y and z
    in turn), or a `Load` or (x, y, z) vector (that direction only); `within=` the deflection allowed (k = F/δ) or
    `k=` a stiffness, one of them; `by=` the slides that move the point or the ground (each at its two ends and its
    middle, a vertical one at its lowest only), or `at=` poses of your own; `torque=` the tightening torque of every
    face-to-face joint no `screw_fits(torque=)` in the same checks() names (none stated: each such joint's band runs
    from closed to zero preload). `aicad help stiffness`."""
    source = caller_source()
    voice = StiffnessOk.voice
    point, ground = arguments(voice, point, ground, source)
    loads, text = loads_of(load, source, voice, point)
    within, k, slides, poses, torque = targets(voice, within, k, by, at, torque, source)
    return StiffnessOk(point=point, ground=ground, loads=loads, within=within, k=k, slides=slides, poses=poses,
                       torque=torque, load_text=text, name=name, source=source)
