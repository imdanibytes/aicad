"""`tip_ok(tip, work, load=, within= or k=, by=[slides])` (R2 spec §4): the tool tip's stiffness against the work, over
the machine's poses, as a band with its terms ranked, a three-way verdict and the target it was judged against.
Measured by `aicad.kernel.tip`.

    cut = cutting_force("hardwood", self.x.cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)
    yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30*N, within=0.1*mm,
                      by=[self.x.travel, self.y.travel, self.x.ztravel])

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.checks import Declaration, check_part, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Port, export_target
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source

# the research's derived targets, k = F/δ (spec §4 "Inputs"): what a missing target is pointed at
TARGETS = ("wood ±0.1mm at 25N is 0.25 N/µm (within=0.1*mm with load=25*N)",
           "aluminium ±0.025mm at 15N is 0.6 N/µm (within=0.025*mm with load=15*N)")


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


@dataclass(frozen=True, eq=False)
class TipOk(Declaration):
    """`tip_ok(...)`'s declaration: `tip` a frame port (a cutter's tip), `work` the part the work is held on,
    `loads` ((label, direction (x, y, z) in the checking assembly's axes, force N), ...) applied in turn at the tip
    and, equal and opposite, at the tip's point carried into the work, the target `within` (a length) or `k` (a
    stiffness), the `slides` that move the tip and the work (the poses: each at its two ends and its middle, a
    vertical one at its lowest only), or `poses` ((label, ((slide, position mm), ...)), ...) given by `at=`, and
    `torque` the tightening torque of every face-to-face joint no `screw_fits(torque=)` names."""

    tip: object = None
    work: object = None
    loads: tuple = ()
    within: Quantity | None = None
    k: Quantity | None = None
    slides: tuple = ()
    poses: tuple = ()
    torque: Quantity | None = None
    load_text: str = ""

    def default_name(self) -> str:
        return f"tip_ok({short_name(self.tip.owner)}.{self.tip.name}, {short_name(self.work)})"

    @property
    def force(self) -> float:
        """The largest of its loads (N)."""
        return max(f for _, _, f in self.loads)

    @property
    def target(self) -> float:
        """Its target stiffness (N/mm): k, or the largest load over `within`."""
        return self.k.value if self.k is not None else self.force / self.within.value


def _loads(load, source) -> tuple[tuple, str]:
    """`load` as `((label, direction, force), ...)` and its words: a force along x, y and z in turn; a `Cut`
    (`cutting_force`) its in-plane resultant along x and along y and its axial force along z; a `Load` or a vector
    (x, y, z) that direction only."""
    from aicad.parts.cutting import Cut
    from aicad.structure.holds import Load

    if isinstance(load, Quantity) and load.dim == "force":
        f = load.value
        if not f > 0:
            raise _bad(f"tip_ok load is a force over 0, the cut you design to, got {load}", source)
        return tuple((axis, d, f) for axis, d in (("x", (1.0, 0, 0)), ("y", (0, 1.0, 0)), ("z", (0, 0, 1.0)))), \
            f"{load} along x, y and z in turn"
    if isinstance(load, Cut):
        r = (load.feed.value ** 2 + load.across.value ** 2) ** 0.5
        if not r > 0:
            raise _bad("tip_ok load: this cut has no force across the tool", source)
        out = [("x", (1.0, 0, 0), r), ("y", (0, 1.0, 0), r)]
        if load.axial.value > 0:
            out.append(("z", (0, 0, 1.0), load.axial.value))
        return tuple(out), (f"the cut's {Quantity(r, 'force')} across the tool along x and y, its "
                            f"{load.axial} along z")
    vector = load.force if isinstance(load, Load) else load
    if isinstance(vector, (tuple, list)) and len(vector) == 3:
        comps = [require(c, "force", "tip_ok load's components", source).value for c in vector]
        f = sum(c * c for c in comps) ** 0.5
        if not f > 0:
            raise _bad("tip_ok load: a vector of no force", source)
        return (("along it", tuple(c / f for c in comps), f),), f"{Quantity(f, 'force')} along ({', '.join(f'{c / f:.3g}' for c in comps)})"
    raise _bad(f"tip_ok load is a force (load=30*N, along x, y and z in turn), a Cut from cutting_force, or a Load "
               f"or (x, y, z) force vector (that direction only), got {value_text(load)}", source)


def _poses(at, source) -> tuple:
    """`at=` as `((label, ((slide, position mm), ...)), ...)`: a list of poses, each a slide's `to()` or a tuple of
    them (a combination: `(self.x.travel.to(150*mm), self.y.travel.to(-150*mm))`)."""
    from aicad.checks import Moved

    out = []
    for pose in (at if isinstance(at, list) else [at]):
        parts = pose if isinstance(pose, tuple) else (pose,)
        positions = []
        for item in parts:
            if not isinstance(item, Moved) or len(item.motions) != 1 or not item.moves:
                raise _bad(f"tip_ok at= is a list of poses, each a slide's to() (self.x.travel.to(150*mm)) or a tuple "
                           f"of them, got {value_text(item)}", source)
            slide, shift = item.motions[0], item.moves[0][1]
            positions.append((slide, round(slide.at + sum(a * b for a, b in zip(shift.vector, slide.vector)), 9)))
        out.append((" and ".join(m.label for m in parts), tuple(positions)))
    return tuple(out)


@declares
def tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, name: str | None = None) -> TipOk:
    """The tool tip's stiffness against the work (R2 spec §4). `tip` a frame port (`self.x.cutter.tip`); `work` the
    part the work is held on (the spoilboard, a table): the force acts at the tip and, equal and opposite, at the
    tip's point carried into it, so the loop between them is what is checked (ISO 230-1), wherever the machine stands.
    `load` a force (along the checking assembly's x, y and z in turn), a `Cut` (`cutting_force`), or a `Load` or
    (x, y, z) vector; `within=` the deflection allowed (k = F/δ) or `k=` a stiffness, one of them; `by=` the slides
    that move the tip and the work (each at its two ends and its middle, a vertical one at its lowest only), or `at=`
    poses of your own; `torque=` the tightening torque of every face-to-face joint no `screw_fits(torque=)` in the
    same checks() names (none stated: each such joint's band runs from closed to zero preload)."""
    source = caller_source()
    if not (isinstance(tip, Port) and tip.kind in ("frame", "datum")):
        raise _bad(f"tip_ok tip is a tool's tip port, a child's frame port (self.x.cutter.tip), got "
                   f"{value_text(tip)}", source)
    work = check_part(export_target(work), "tip_ok work (the part the work is held on: self.y.spoil)", source)
    loads, text = _loads(load, source)
    if (within is None) == (k is None):
        raise _bad(f"tip_ok needs one target, within= (the deflection allowed at the load) or k= (a stiffness), not "
                   f"{'both' if within is not None else 'neither'}: the research's derived cases: {TARGETS[0]}; "
                   f"{TARGETS[1]}", source)
    if within is not None:
        within = require(within, "length", "tip_ok within (the deflection allowed: within=0.1*mm)", source)
        if not within.value > 0:
            raise _bad(f"tip_ok within is a deflection over 0, got {within}", source)
    if k is not None:
        k = require(k, "stiffness", "tip_ok k (a stiffness: k=0.3*N/um)", source)
        if not k.value > 0:
            raise _bad(f"tip_ok k is a stiffness over 0, got {k}", source)
    from aicad.kits.mech.checks import motion_of
    from aicad.kits.mech.slide import Slide

    slides = tuple(motion_of(s, "tip_ok by", source) for s in (by if isinstance(by, (list, tuple)) else [by]))
    if not all(isinstance(s, Slide) for s in slides):
        raise _bad(f"tip_ok by is the slides that move the tip and the work, [self.x.travel, self.y.travel], got "
                   f"{value_text(by)}", source)
    poses = _poses(at, source) if at is not None else ()
    if torque is not None:
        torque = require(torque, "torque", "tip_ok torque (every face-to-face joint's: torque=0.5*N*m)", source)
        if not torque.value > 0:
            raise _bad(f"tip_ok torque is the torque the screws are tightened to, over 0, got {torque}", source)
    return TipOk(tip, work, loads, within, k, slides, poses, torque, text, name=name, source=source)
