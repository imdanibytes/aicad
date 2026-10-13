"""`cables_ok(self, by=[...])` (W1 spec §6): one call checking every cable below this assembly and every chain that
carries one, each rule a check of its own, named, sourced and measured on the solved cables
(`aicad.kernel.cable_checks`). `by` names the motions, as `turns` takes them: the poses the worst and the shortest
lengths are sampled over. Pure Python.

    yield from cables_ok(self, by=[self.x.travel, self.y.travel, self.x.ztravel])"""
from dataclasses import dataclass

from aicad.checks import Declaration, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, port_origin
from aicad.core.units import value_text
from aicad.errors import caller_source

RULES = ("bend", "turn", "rated", "reaches", "strain", "length", "slack", "current", "resistance", "life")
CHAIN_RULES = ("slot", "width", "stack", "fill", "narrow", "mass")


@dataclass(frozen=True, eq=False)
class CableRule(Declaration):
    """One of `cables_ok`'s per-cable rules (`RULES`) for `cable` (a `Cable` below `machine`), sampled over
    `motions` (`by=`)."""

    machine: object = None
    cable: object = None
    rule: str = ""
    motions: tuple = ()

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.cable)}): {self.rule}"


@dataclass(frozen=True, eq=False)
class ChainRule(Declaration):
    """One of `cables_ok`'s per-chain rules (`CHAIN_RULES`) for `chain` (a `DragChain`) and the `cables` in the model
    riding it."""

    machine: object = None
    chain: object = None
    cables: tuple = ()
    rule: str = ""

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.chain)}): {self.rule}"


def cables_below(machine) -> tuple:
    """Every `Cable` below `machine`, at any depth, in tree order."""
    from aicad.parts.cables import Cable

    out = []

    def walk(part):
        for child in part.children.values():
            if isinstance(child, Cable):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(machine)
    return tuple(out)


def chains_of(cables) -> tuple:
    """The drag chains `cables` ride, once each, in order."""
    return tuple({id(c): c for cable in cables for c in cable.chains}.values())


def _assemblies(top) -> list:
    out = [top]
    for c in top.children.values():
        if c.kind == "assembly":
            out += _assemblies(c)
    return out


def waypoint_motions(cable) -> list:
    """`[(what, motion), ...]`: each motion its build() declares (`parts.cables.declared_motions`, at or below the
    cable's assembly) that moves one of the cable's ends, clips or chains, with the port or chain it moves."""
    from aicad.parts.cables import declared_motions, motions_of

    first = {}
    for what, part in [(p, port_origin(p).owner) for p in cable.stops] + [(c, c) for c in cable.chains]:
        moving, rolling = motions_of(part, cable.owner)
        for k in moving | rolling:
            first.setdefault(k, what)
    found = {}
    for holder in _assemblies(cable.owner):
        for m in declared_motions(holder):
            if id(m) in first and id(m) not in found:
                found[id(m)] = (first[id(m)], m)
    return list(found.values())


def override_of(motion) -> str | None:
    """The `-o` override that sets where `motion` is (W1 spec §5, Decision 21): the parameter, at its own assembly or
    the highest above it, holding the very value given as its `at=` (`Slide(..., at=self.pos)` in an assembly built
    `XStage(pos=self.x_pos)`): a root's bare (`x_pos`), another's by its path (`router.x.pos`); None when no parameter
    holds it."""
    value = getattr(motion, "at_value", None)
    if value is None:
        return None
    found, holder = None, motion.part.owner
    while holder is not None:
        for name in type(holder)._param_specs:
            if vars(holder).get(name) is value:
                found = (holder, name)
        holder = holder.owner
    if found is None:
        return None
    part, name = found
    return name if part.owner is None else f"{part.path}.{name}"


@declares(many=True)
def cables_ok(machine, *, by=()) -> tuple:
    """Each of `RULES` for every cable below `machine` (`self`, at any depth: the root's vouches for its
    sub-assemblies' cables) and each of `CHAIN_RULES` for every chain one rides (W1 spec §6), the poses over `by`:
    the motions (`mech.Slide`s and `mech.Swing`s, or a sub-assembly's exported travel) that move the cables' ends,
    clips and chains, every one of them listed. A tuple of declarations; refused at the call for a motion left out."""
    from aicad.kits.mech.checks import motion_of, unexported
    from aicad.kits.mech.slide import Slide
    from aicad.kits.mech.swing import Swing
    from aicad.parts.cables import model_cables

    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"cables_ok takes the assembly whose cables it checks, cables_ok(self, by=[...]) in its "
                         f"checks(), got {value_text(machine)}", code="bad-check-args", source=source)
    motions = tuple(motion_of(m, "cables_ok by", source) for m in (by if isinstance(by, (list, tuple)) else [by]))
    for m in motions:
        if not isinstance(m, (Slide, Swing)):
            raise ModelError(f"cables_ok by= lists the motions that move the cables' ends (mech.Slide, mech.Swing, or "
                             f"a sub-assembly's exported travel: self.x.travel), got {value_text(m)}",
                             code="bad-check-args", source=source)
        fix = unexported(machine, m)
        if fix is not None:
            raise ModelError(f"cables_ok by: {short_name(m.part)}'s motion is inside a sub-assembly that does not "
                             f"export it: {fix}", code="encapsulation", source=source)
    cables = cables_below(machine)
    if not cables:
        raise ModelError(f"cables_ok: {machine.path} has no Cable below it: declare one in build(), "
                         f"Cable(\"CF10_4X05C\", ends=(a, b), via=[...])", code="bad-check-args", source=source)
    listed = {id(m) for m in motions}
    for cable in cables:
        for what, m in waypoint_motions(cable):
            if id(m) not in listed:
                raise ModelError(f"cables_ok: {short_name(cable)}'s {getattr(what, 'name', what)} moves with "
                                 f"{short_name(m.part)}'s motion, which by= does not list: add its travel (exported: "
                                 f"self.<child>.travel) to cables_ok(self, by=[...])", code="bad-check-args",
                                 source=source)
    out = [CableRule(machine, c, rule, motions, name=f"cables_ok({short_name(c)}): {rule}", source=source)
           for c in cables for rule in RULES]
    for chain in chains_of(cables):
        riding = tuple(c for c in model_cables(chain) if any(chain is x for x in c.chains))
        out += [ChainRule(machine, chain, riding, rule, name=f"cables_ok({short_name(chain)}): {rule}", source=source)
                for rule in CHAIN_RULES]
    return tuple(out)
