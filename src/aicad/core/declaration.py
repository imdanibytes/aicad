"""The check declaration protocol's base (spec §4.2): what a check declaration is (`Declaration`, measured where
`Measured` says), the generic `Check`, the stack check `Stack.check` makes, the part a check names (`check_part`,
`short_name`) and the evaluated `mass` a part reads inside `checks()`. It lives in the core layer so core features
can make checks without importing `aicad.checks`, which re-exports all of it (the design audit's layering, phase 2).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar, NamedTuple

from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern, Port, export_target
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source
from aicad.levels import check_runs_at
from aicad.run_context import checking_part as _CHECKING


class Measured(NamedTuple):
    """Where the kernel measures a declaration type (`Declaration.measured_by`), as `"module:function"` strings the
    kernel imports on first use (this layer never imports it). Each is called `fn(node, decl, call)`
    (`kernel.measure.Call`). `names`, when given, runs first and outside the guard: it refuses a part the check names
    that the checking node cannot reach, as a bad declaration is reported, and what it returns is `call.named`.
    `measure` runs guarded: an `AicadError` fails the check in its own words, any other exception as the kernel's
    failure to measure it. `guarded=False` lets every error through to the build's `on_error` (a `check()`, whose
    function is the user's)."""

    measure: str
    names: str | None = None
    guarded: bool = True


@dataclass(frozen=True)
class Declaration:
    """Base of every check declaration. `name` is the display name, or None
    for the helper's default.

    A declaration type says where it is measured (`measured_by`) and which declarations of the same `checks()` it
    depends on (`depends_on`): the check cache keys a check on exactly those."""

    measured_by: ClassVar[Measured | None] = None
    # check levels (`aicad.levels`): the forms it has, coarse to exact, of fast, medium and heavy; a run at a level
    # measures each check at its heaviest form at or below it, and leaves out one whose lightest is above it
    # (`build_order` and the analysis kits' declarations are heavy alone)
    levels: ClassVar[tuple] = ("fast",)
    # what it is about: one "part", one "joint" (two parts that meet, a screw through them), or an "assembly" (how its
    # parts work together: a motion, stiffness, a belt, the wiring). A build after an edit (`--level edit`) measures the
    # first two, and says the third is still to run
    scope: ClassVar[str] = "part"
    # W3 (Decision 24): the "module:function" that settles a sweep's `pressed` pairs where this declaration is among
    # the same checks(): `settle(node, sweep, declared, measure) -> CheckResult` (a limit switch's trips_ok)
    settles_pressed: ClassVar[str] = ""
    # P3: an analysis kit's declaration (`aicad.analysis.kits`), which `aicad analyse` runs and tables
    analysis: ClassVar[bool] = False
    # whether the check cache keys it (an analysis that reads records of any part below: never kept)
    keyed: ClassVar[bool] = True
    # whether its result depends on where the checking part stands: gravity, the desk, words in the world's axes. A type
    # that reads only its own assembly says False, and the check cache replays it wherever a pose of the machine above
    # puts that assembly (#262)
    reads_world: ClassVar[bool] = True
    # s: its cost before it has been measured once (`check_pool.estimate`: the parallel plan, `--fail-fast`'s
    # cheapest first); None: its type's default there
    typical_seconds: ClassVar[float | None] = None
    # whether a `--fail-fast` run measures it before the other long checks: the one most likely to refuse (build_order)
    refuses_first: ClassVar[bool] = False
    # `((name, Moved), ...)`: the poses of its assembly a declaration names (`mech.poses_ok(names=)`), which `--pose` takes
    posed = ()

    name: str | None = field(default=None, kw_only=True)
    source: str | None = field(default=None, kw_only=True)
    # (the after-probe's stuck point #12): the check function that declared it (`@declares`: "tip_ok"), which
    # `--only`/`--skip` match beside its name; None for a generic `check()` and a declaration made without one
    function: str | None = field(default=None, kw_only=True, compare=False, repr=False)
    # check levels: the level this check sits at, moved from its type's (`runs_at="heavy"`: a slow custom check run
    # only at heavy; `runs_at="fast"`: a sweep cheap enough to run exactly every build), its heaviest form run from
    # there up; set by `@declares` from the call's `runs_at=` (`aicad.levels.form_at`), so in its cache key
    runs_at: str | None = field(default=None, kw_only=True, repr=False)

    @property
    def label(self) -> str:
        return self.name if self.name is not None else self.default_name()

    def default_name(self) -> str:
        raise NotImplementedError  # builtin-ok: abstract; every declaration type overrides it

    def depends_on(self, declared: list) -> list:
        """The declarations of the same `checks()` (`declared`, in order) this check reads as it measures: a
        subsequence of `declared`, none by default. The check cache keys the check on them."""
        return []

    # the analysis kits' material properties a keyed check reads (`[materials.<name>] <key>`, analysis layer §2.8):
    # the check cache keys it on them (its base leaves them out, so a project's conductivity re-keys no other check)
    material_reads: ClassVar[tuple] = ()

    def facet_reads(self) -> tuple:
        """`((facet, part), ...)`: the facets of parts this check reads where an analysis may solve them (analysis
        layer P4, §2.8: the check cache leaves it unkept in a run that solves one over them), none by default; part
        None: any part of its checking assembly (a loop's members, read as it measures)."""
        return ()

    # what it feels of the design's surroundings (`aicad.core.surroundings`: `AIRY`, `HEAVY`), read as it measures by
    # `aicad.profile.surroundings`: measured again in a sim that changes them. An analysis says it for all that rests on it
    surrounded_by: ClassVar[tuple] = ()

    # whether it reads every case of its assembly's sims at once (the swing between two phases, a life over them all):
    # measured once, not again in each (`aicad.analysis.cases`)
    across_cases: ClassVar[bool] = False

    def meshes(self) -> tuple:
        """`((part, Sizing), ...)`: how fine a mesh this check needs of each part it solves inside
        (`aicad.analysis.elements.Sizing`), none by default. A part has one mesh, as fine as the finest of these in the
        whole design, measured or not (`aicad.analysis.kernel.part_mesh`)."""
        return ()

    def shares(self) -> object:
        """A key (hashable) for a reading this check makes that another check of the run may make too (a kit's
        costly model of the assembly, read once per process): the parallel checks (`check_pool.plan`) measure the
        checks of one key in one process, one after another, so it is made once. None (the default): none."""
        return None

    def held_flat(self) -> tuple:
        """The parts this check holds flat, which the run keeps for its process's `build` hook (`Process.build`: a
        board that `wood.movement_ok` names, its `wood-cup` dropped), none by default."""
        return ()

    def ports_read(self) -> tuple:
        """The ports this check reads that no joint names (an event's point and the plane it reaches), which the run
        keeps so the `unused-port` lint counts them used (`kernel.lint.read_by_checks`), none by default."""
        return ()


def moved(made, runs_at):
    """`made` (a declaration, or a tuple or list of them) with each declaration moved to `runs_at` (check levels: a
    level's name, validated, `bad-check-args` otherwise; None leaves each where its type puts it), and returned. Every
    function that declares checks takes `runs_at=` through here: `aicad.checks.declares` for the functions it wraps,
    and by hand in those it does not (an analysis kit's, which names its own `function`; `build_order`; a bundle such
    as `thread.clamp_checks`)."""
    runs_at = check_runs_at(runs_at)
    if runs_at is not None:
        for d in (made if isinstance(made, (tuple, list)) else (made,)):
            if isinstance(d, Declaration):
                object.__setattr__(d, "runs_at", runs_at)
    return made


def short_name(part: "Part | PartPattern") -> str:
    """A part as a check's default name shows it: its own name (`lid`), else its path. Kits name their checks with
    it (`mech.meshes_ok`). A part below a direct child of the part whose checks run (A1: an export) is named by its path
    from there (`x.carriage`), so the two axes' carriages are told apart; the checking part itself by its own name."""
    checking = _CHECKING.get()
    owner = part.owner if isinstance(part, PartPattern) else part._owner
    if checking is not None and owner is not None and owner is not checking and part is not checking:
        names, p = [], part
        while p is not None and p is not checking:
            names.append(p.name if isinstance(p, PartPattern) else p._name)
            p = p.owner if isinstance(p, PartPattern) else p._owner
        if p is checking and all(names):
            return ".".join(reversed(names))
    return part._name or part.path


@dataclass(frozen=True, eq=False)
class StackCheck(Declaration):
    """`levels.check(layer, part, tol, within=False)` (L1 spec §2; `aicad.core.stack.Stack.check`): the direct child
    `part` (or a part pattern: each instance), as placed, spans exactly `layer` along the stack's axis, within `tol`,
    in the checking part's frame (`kernel.measure._stack_check`); `within`, it lies inside the level instead."""

    measured_by = Measured("aicad.kernel.measure:run_stack_check", names="aicad.kernel.measure:name_stack")
    scope = "joint"

    stack: object = None
    layer: str = ""
    part: object = None
    tol: Quantity | None = None
    within: bool = False

    def default_name(self) -> str:
        return f"stack({self.layer}, {short_name(self.part)})"


@dataclass(frozen=True, eq=False)
class Check(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_check", guarded=False)  # its function is the user's
    scope = "part"

    ok: bool = False
    measured: object = None
    expected: object = None
    # a failed check's message ends ": <fix>"; a passed one's message is its `note`, else "measured <measured>,
    # expected <expected>", else "passed" (G1: a kit's analytic checks, `aicad.checks.check_of`)
    fix: str | None = field(default=None, kw_only=True)
    note: str | None = field(default=None, kw_only=True)

    def default_name(self) -> str:
        return "check"


def check_part(value: object, what: str, source: str | None, *, tool: bool = False) -> "Part | PartPattern":
    """A part (an `Assembly` too: all its bodies) or a part pattern (every
    instance); anything else is `not-a-child`, and a `Tool` (or a pattern
    of one) is `bad-check-args` (spec M2d §1) unless `tool` (no_interference
    checks a tool's envelope). Kits validate their checks' parts with it
    (`mech.meshes_ok`, `mech.turns_ok`)."""

    value = export_target(value) if isinstance(value, Port) and value.kind == "part" else value  # A1: a part port
    if not isinstance(value, (Part, PartPattern)):
        raise ModelError(
            f"{what}: expected a child Part like self.lid (or a part pattern like self.posts), got {value_text(value)}",
            code="not-a-child", source=source,
        )
    if not tool:
        _not_a_tool(value.prototype if isinstance(value, PartPattern) else value, value, source)
    return value


def _not_a_tool(part: Part, named: object, source: str | None) -> None:
    from aicad.core.boolean import TOOL_CHECK  # boolean imports part, which imports nothing of this module

    if part.kind == "tool":
        raise ModelError(f"{named.path} {TOOL_CHECK}", path=named.path, code="bad-check-args", source=source)


def weighed(call: str, parts: tuple, source: str | None, outside: str) -> tuple:
    """`(reader, parts)` for a check that reads the evaluated model (`mass`, `centre_of_mass`, `rest_points`): the
    running checks' `kernel.mass.MassReader`, and `parts` with a part port as the part it exports (A1). Outside a
    build's checks, or for anything but a part or part pattern, `bad-check-args`."""
    from aicad.check_run import current

    run = current()
    if run is None or run.mass is None:
        raise ModelError(f"{call}(...) reads the evaluated model: call it inside checks() while a build runs{outside}",
                         code="bad-check-args", source=source)
    parts = tuple(map(export_target, parts))
    for p in parts:
        if not isinstance(p, (Part, PartPattern)):
            raise ModelError(f"{call} takes parts or part patterns (self.gantry), got {value_text(p)}",
                             code="bad-check-args", source=source)
    return run.mass, parts


def read_at(fn, *args, source: str | None):
    """`fn(*args)`, a refusal of the reader's (a part of another build) placed at the check's line."""
    try:
        return fn(*args)
    except ModelError as err:
        raise ModelError(err.message, code="bad-check-args", source=source) from None


def mass(part, *more) -> Quantity:
    """The evaluated mass of `part` and `more` (child parts, part patterns, any part of the build) inside `checks()`
    (G2b spec §3): each body's volume times its material's density, as `aicad measure`'s `mass()`; `part.mass` is
    the same. Outside a build's checks there is no evaluated model: `bad-check-args`, naming `aicad measure`."""
    source = caller_source()
    reader, parts = weighed("mass", (part, *more), source, "; outside one, aicad measure FILE \"mass(<path>)\"")
    return Quantity(sum(read_at(reader, p, source=source) for p in parts), "mass")
