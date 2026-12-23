"""The fab pack's declarations (F1 spec §1.2): records `checks()` may yield beside its checks. A record is not a
`Declaration`: it is never run, cached or printed as a check (the router keeps its check count); the pack reads it
(`kernel.measure.records_of`). Pure Python."""
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, moved
from aicad.core.graph import ModelError
from aicad.errors import caller_source


@dataclass(frozen=True)
class PackRecord:
    """What `checks()` may yield that is a fact for the pack, not a check; `source` is the caller's line."""

    source: str | None = None


@dataclass(frozen=True)
class Buy(PackRecord):
    """`designation` an item the model draws no body for, `qty` how many, `unit` ("each", "m", "ml"), `why` what it is
    for. Its BOM row reads `source: declared`."""

    designation: str = ""
    qty: float = 1
    unit: str = "each"
    why: str = ""
    spec: str | None = None  # where the item is specified (buy's `source=`: a URL, a datasheet)


def buy(designation: str, qty, *, unit: str = "each", why: str, source: str | None = None) -> Buy:
    """A BOM row for something bought that the model draws no body for (the gas strut, the PSU, a tube of
    threadlocker), in `checks()`: `buy("Mean Well LRS-350-24", 1, why="the 24V supply")`. `qty` is over 0; `why` says
    what it is for; `unit` is "each" unless it is sold by length or volume ("m", "ml"). `source` is where the item is
    specified (a URL or a datasheet), written in the row's note. Its row reads `source: declared`."""
    from aicad.checks import _CHECKING

    line = caller_source()
    if _CHECKING.get() is None:
        raise ModelError("buy(...) goes in checks(): yield it there, as in yield buy(\"PSU\", 1, why=\"what it is for\")",
                         code="bad-check-args", source=line)
    if not isinstance(designation, str) or not designation.strip():
        raise ModelError("buy needs a designation, the item's name: buy(\"PSU\", 1, why=\"what it is for\")",
                         code="bad-check-args", source=line)
    if isinstance(qty, bool) or not isinstance(qty, (int, float)) or not qty > 0:
        raise ModelError(f"buy(\"{designation}\"): the quantity must be a number over 0; fix: buy(\"{designation}\", "
                         f"1, why=\"what it is for\")", code="bad-check-args", source=line)
    if not isinstance(why, str) or not why.strip():
        raise ModelError(f"buy({designation}) says nothing of what it is for; fix: buy(\"{designation}\", {qty:g}, "
                         f"why=\"what it is for\")", code="bad-check-args", source=line)
    return Buy(line, designation.strip(), qty, unit, why.strip(), source)


@dataclass(frozen=True)
class StepNote(PackRecord):
    """A build step's own note (F1 spec §5): `part` the child the note is for, `text` what the builder does at that
    step (press the heat-set inserts first). The build order prints it under the part's step."""

    part: object = None
    text: str = ""
    how: str = ""  # how the part goes on, where aicad cannot see it ("heated on", "shimmed"): the step's verb


def step_note(part, text: str, *, how: str | None = None) -> StepNote:
    """A note for the build step that fits `part` (a direct child), in `checks()`: `step_note(self.lid, "press the
    inserts first")`. `build_order` prints it under that step. `how` (a few words) says how the part goes on where
    aicad cannot see it, and leads the step's line: `step_note(self.bearing, "heat it to 80C on the induction heater",
    how="heated on")`, `step_note(self.cap, "shim it to 0.05mm end play", how="shimmed")`. An empty text, or a part
    that is not a child of the checking assembly, is refused (`bad-check-args`)."""
    from aicad.checks import _CHECKING
    from aicad.core.part import Part

    line = caller_source()
    checking = _CHECKING.get()
    if checking is None:
        raise ModelError("step_note(self.<child>, \"...\") goes in checks(): yield it there", code="bad-check-args",
                         source=line)
    if not isinstance(part, Part) or part.__dict__.get("_owner") is not checking:
        raise ModelError("step_note names the step by the part it fits, a direct child of this assembly: "
                         "step_note(self.<child>, \"what to do at that step\")", code="bad-check-args", source=line)
    if not isinstance(text, str) or not text.strip():
        raise ModelError(f"step_note({part.name}) says nothing: step_note(self.<child>, \"what to do at that step\")",
                         code="bad-check-args", source=line)
    if how is not None and (not isinstance(how, str) or not how.strip()):
        raise ModelError(f"step_note({part.name}) how= is a few words, how it goes on (\"heated on\"), got "
                         f"{how!r}", code="bad-check-args", source=line)
    return StepNote(line, part, text.strip(), (how or "").strip())


@dataclass(frozen=True, eq=False)
class BuildOrder(Declaration):
    """`build_order(self, ...)`'s declaration (F1 spec §5): the order the checking assembly's direct children go on,
    planned by greedy disassembly and verified (`kernel.build_order`). `order` the children an agent wants in that
    order (a partial build order); `at` the positions each step is verified in (`reach`'s `at=`; None: the union of
    the assembly's own `reach` positions); `default` True for the one the pack runs on an assembly that declares no
    build_order. Heavy alone (`aicad.levels`): a fast or medium build declares it and does not run it; `aicad build
    --level heavy`, `aicad export --format fab` (which runs heavy) and `aicad build --only build_order` do."""

    measured_by = Measured("aicad.kernel.build_order:run_build_order")
    reads_world = False  # planned in the assembly's own axes, as it is put together on the bench

    order: tuple = ()
    at: object = None
    default: bool = False
    base: object = None  # the child its exploded views keep still (a Part); None: step 1
    refuses_first = True
    levels = ("heavy",)  # a class attribute, not a field: run at heavy (the pack's level) or by --only

    def default_name(self) -> str:
        return "build_order"

    def depends_on(self, declared: list) -> list:
        """The `reach`es of the same checks(): its default `at=` and `empty=` (`kernel.build_order`)."""
        from aicad.checks import Reach

        return [d for d in declared if isinstance(d, Reach)]


def build_order(self, *, order=None, at=None, base=None, name: str | None = None, runs_at: str | None = None):
    """The order this assembly's direct children go on, planned and verified (F1 spec §5), in `checks()`:
    `yield build_order(self)`. It plans by greedy disassembly read backwards: each step's own screws reached (each
    with its tool), a straight way on (a carriage along its rail, until clear of the rail's end), the parts held by
    `joint()` alone coming with it, a sub-assembly as one unit, unless no order frees the children so: then it opens
    the sub-assemblies in the way, by itself (GitHub #48), their parts going on in this order's steps between their
    siblings' ("block opened: block.cap goes on after crank"), what remains of each still one unit where it can, and
    two parts locked in each other's way (a piston and its pinned rod in the bore) go on together, put together on
    the bench first (`kernel.build_order`'s **Opening**); the order found is verified once more. Ties go the
    agent's `order=` first (a list of children in the order they go on), then a part others stand on first (one that
    holds them up: a part hung under another, screwed to it alone, goes on after it), then the larger, then by name.
    `at=` the positions each step is verified in, as `reach` takes them (`y.travel.to(150*mm)`, `any_of([...])`;
    default: the union of this assembly's own `reach(at=)` positions). Heavy alone: `aicad build` at fast or medium
    declares it and does not run it; `aicad build --level heavy`, `aicad export --format fab` and `aicad build --only
    build_order` do, and the check cache keeps its result. A failure: `no-build-order` names each part no order frees and what blocks it;
    `build-order-broken` the first step of `order=` that cannot be kept. `base=` (a direct child) is the part an
    exploded view (`aicad render --explode`, `--steps`, the pack's assembly pictures) keeps still, every other part
    shown moved from it: the frame, where a part put together on the bench goes on first (default: step 1, the first
    part fitted). It changes no step."""
    from aicad.checks import _CHECKING
    from aicad.core.part import Part

    line = caller_source()
    checking = _CHECKING.get()
    if checking is None:
        raise ModelError("build_order(self) goes in checks(): yield build_order(self) there", code="bad-check-args",
                         source=line)
    if self is not checking:
        raise ModelError("build_order(self) orders the checking assembly's own children: yield build_order(self) in "
                         "its checks()", code="bad-check-args", source=line)
    items = [] if order is None else list(order) if isinstance(order, (list, tuple)) else [order]
    for p in items:
        if not isinstance(p, Part) or p.__dict__.get("_owner") is not self:
            raise ModelError("build_order(order=[...]) lists this assembly's direct children in the order they go on: "
                             "build_order(self, order=[self.<child>, self.<child>])", code="bad-check-args",
                             source=line)
    if len({id(p) for p in items}) != len(items):
        raise ModelError("build_order(order=[...]) lists a child twice: list each once, in the order they go on",
                         code="bad-check-args", source=line)
    if base is not None and (not isinstance(base, Part) or base.__dict__.get("_owner") is not self):
        raise ModelError("build_order(base=) is one of this assembly's direct children, the one its exploded views keep "
                         "still: build_order(self, base=self.<child>)", code="bad-check-args", source=line)
    at = _at(at, line)
    if name is not None and (not isinstance(name, str) or not name.strip()):
        raise ModelError("build_order(name=) is a non-empty string", code="bad-check-args", source=line)
    return moved(BuildOrder(order=tuple(items), at=at, base=base, name=None if name is None else f"build_order({name.strip()})",
                            source=line, function="build_order"), runs_at)


def _at(at, line):
    """`build_order(at=)` as `reach(at=)` takes it: a position, a list of them together, or `any_of([...])`."""
    from aicad.access import AnyOf
    from aicad.checks import Moved, combine

    if isinstance(at, (list, tuple)):
        if not at or not all(isinstance(m, Moved) for m in at):
            raise ModelError("build_order at= takes a position, slide.to(70*mm), a list of them together, or "
                             "any_of([...]), as reach(at=) does", code="bad-check-args", source=line)
        at = combine(list(at)) if len(at) > 1 else at[0]
    if at is not None and not isinstance(at, (Moved, AnyOf)):
        raise ModelError("build_order at= takes a position, slide.to(70*mm), a list of them together, or any_of([...]), "
                         "as reach(at=) does", code="bad-check-args", source=line)
    return at
