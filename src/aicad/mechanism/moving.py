"""What a motion moves: its base class (`Exported`), the parts a sweep reads as its units (`sweep_units`, `leaf_parts`), each
unit's motion with several slides at positions (`grid_step`), and the rule that a motion named in a check is exported as
a part is (`unexported`, `named_moving`). A kit's motions and the core's sweeps read them from here.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad import flexible
from aicad.core.declaration import check_part, short_name
from aicad.core.graph import ModelError, bad_check_args as _bad
from aicad.core.motions import Composed, sum_shifts
from aicad.core.part import Part, export_gap, export_name, export_target, one_level, port_origin
from aicad.core.part_class import build_name, export_hint
from aicad.core.relations import below
from aicad.core.units import value_text
from aicad.errors import ADDRESSING
from aicad.traits import has

ONCE = "give each axis once; for a dual-drive gantry, the one slide that carries it"  # (I9)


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


def undrawn(part) -> bool:
    """W2: a clip with no body (a printed tie slot: its slots are its host's cut, its tie listed, not drawn). Asked of
    the class first, never as `getattr(part, "drawn", True)`: a part's `__getattr__` lists its whole roster and reads
    the caller's source to refuse a missing name, and the sweep asks this of every unit at every step (+16s on the
    router)."""
    return has(part, "clip") and not part.drawn


def sweep_units(assembly) -> tuple:
    """What a sweep of `assembly` measures one by one (A1 spec §3): the leaf parts below it, a sub-assembly replaced
    by its own parts, recursively; `Tool`s left out, and sheaths (sheaths spec §1: its members stand for it, read at
    its bundle's D/2 where they share a span, as `kernel.units` reads them). A direct child part is its own unit, as
    before."""
    out = []

    def walk(a):
        for c in a.children.values():
            if c.kind == "tool" or undrawn(c) or not flexible.swept(c):  # W2: a printed tie slot has no body
                continue
            if c.kind == "assembly":
                walk(c)
            else:
                out.append(c)

    walk(assembly)
    return tuple(out)


def leaf_parts(parts) -> tuple:
    """`parts` as a sweep's units (`sweep_units`): a sub-assembly replaced by its own parts, recursively (A1: D1's
    `Slide(self.cover)` of a cover assembly moves the cover's parts, and a ride on one rides on its parts)."""
    out = []
    for p in parts:
        if undrawn(p):  # W2: a printed tie slot, carried with its host, has no body
            continue
        out.extend(sweep_units(p) if getattr(p, "kind", None) == "assembly" else (p,))
    return tuple(out)


def assemblies_in(parts) -> tuple:
    """The sub-assemblies among `parts` and every one below them (R1: a port an assembly owns moves as it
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


def moves_slide(a, b) -> bool:
    """Whether slide `a` moves slide `b`'s part (a stacked stage: b's carriage on a's)."""
    moved = {id(p) for p in leaf_parts(a.moving)}
    return all(id(p) in moved for p in leaf_parts((b.part,)))


def moved_by(slides) -> tuple:
    """Each slide's `(units it moves, drag chains it rolls)` for `_moves_at` (W3 speed pass: read once per line, not
    per pose: the parts a slide moves are the same at every position). A moved
    sub-assembly and those below it too, as `Slide.to()` keys them (a port on an assembly itself stayed where it was
    built, 150mm off)."""
    return tuple(((*leaf_parts(s.moving), *assemblies_in(s.moving)), tuple(s.chains)) for s in slides)


def _moves_at(slides, positions, movers=None) -> dict:
    """Each moving unit's motion with the slides at `positions` (mm), by id: the sum of the slides that move it (A1:
    of those in one frame; slides of two sub-assemblies, whose axes differ, composed); a drag chain's loop half its
    slide's (R1). A slide that moves a sub-assembly moves each of its units (`leaf_parts`, as `_relative` reads it), so
    a unit with a slide of its own inside it (an axis' carriage on a gantry) is moved by both (the kernel
    gives a unit's own motion precedence over its sub-assembly's, so a sub-assembly's alone dropped the gantry's)."""
    out = {}
    for s, p, (members, chains) in zip(slides, positions, moved_by(slides) if movers is None else movers):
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


def grid_step(slides, positions, movers=None):
    moves = _moves_at(slides, positions, movers)
    label = ", ".join(s.label(round(p, 6)) for s, p in zip(slides, positions))
    return label, tuple(moves.values())


def _holder(motion):
    """The assembly holding `motion`: its `frame` (a linkage's or a cam drive's, the assembly whose build() makes it;
    another's, its part's owner), else its part's owner."""
    return motion.frame if isinstance(motion, Exported) else motion.part.owner


def exported_motion(assembly, motion) -> bool:
    """Whether `motion` (declared in a sub-assembly below `assembly`) is exported up to one of `assembly`'s direct
    children (A1 spec §2): that child has a motion port whose origin is it."""
    holder = _holder(motion)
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
    holder = _holder(motion)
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


def named_moving(assembly, parts, what: str, source, whose: str | None = None, motion=None, call: str | None = None
              ) -> None:
    """Refuse a moving part that is not a direct child of `assembly` (`check_part`, then its owner), unless `motion`,
    the motion moving it, is exported up to one of `assembly`'s direct children (A1), or is a linkage's or a cam
    drive's that `assembly` makes, which moves parts at any depth below it (`nests`, relations spec §5.5). An
    unexported one names the exports to add as `unexported` does for drives, sag, lifts and belt_ok
    (`self.port("travel", self.slide)`).
    `call` begins each refusal, `"turns slide: "` by default; reach's position gives "" (refused
    as the kernel refuses any part a check names, under the check's own name: `kernel.access.name_position`)."""
    if not isinstance(assembly, Part):
        raise _bad(f"turns assembly: expected the assembly whose checks() this is (self), got "
                   f"{value_text(assembly)}", source)
    whose = whose or f"a {what}'s moving parts"
    head = f"turns {what}: " if call is None else call
    for m in parts:
        check_part(m, head.removesuffix(": ") or what, source)
        if m.owner is assembly or (motion is not None and exported_motion(assembly, motion)):
            continue
        if isinstance(motion, Exported) and motion.nests and motion.frame is assembly and below(assembly, m):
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


def own_axis(assembly, motion) -> tuple:
    """The part whose port a swing of `assembly`'s own turns about (`Swing.about`): named by the user,
    so resolved as any check's named part (a direct child's, or exported up to one: a grandchild's port is refused);
    () for an exported swing, whose axis its own assembly holds, or any other motion."""
    about = getattr(motion, "about", None)
    return (about.owner,) if about is not None and motion.part.owner is assembly else ()


def declared_motions(assembly) -> tuple:
    """The `mech` motions with parts to move (`Slide`, `Swing`, `Follower`) that `assembly`'s build() keeps: in its
    attributes (and lists of them) and its motion ports, once each."""
    found = []
    for value in vars(assembly).values():
        found += [m for m in (value if isinstance(value, (list, tuple)) else (value,)) if isinstance(m, Exported)]
    found += [export_target(p) for p in assembly.ports.values() if getattr(p, "kind", None) == "motion"]
    return tuple({id(m): m for m in found if hasattr(m, "moving")}.values())
