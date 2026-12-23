"""One check run's state (check registry spec §2): what `kernel.measure.run_checks` keeps while it measures a built
tree, in one object, so a run is one thing to install, read, or hand on (a worker gets it through
`contextvars.copy_context()`, or by being given the object).

- **Memos**, each a dict the module named fills as it reads: `units` (`kernel.measure`'s measured units),
  `views` and `memo` (`kernel.units`: each checking node's flat view; paths and units by node and part), `graphs`
  (`kernel.connections`: one connection graph per assembly), `plans` (`kernel.cables`: each cable's plan), `facts`
  (`kernel.cable_common`: each cable solved and sampled), `circuits` (`kernel.measure.circuits_for`: each root's
  circuit walk), `landings` (`kernel.measure.landings_for`: each root's cables' cores on their pins, W5), `nets`
  (`kernel.measure.nets_for`: each root's nets, W5), `backbone` (`analysis.kernel.backbone_reader`: each root's
  analysis backbone and the facets solved on it), `loops` (`kernel.tip`: a tip loop's geometry), `records` (F1: the `buy` and `step_note` records
  each part's checks() yielded, by the part's id).
- `mass`: the run's `kernel.mass.MassReader`, which `aicad.checks.mass()` and `part.mass` read inside checks().
- `facets` (P4): the run's facet store, which the analysis backbones solve through (`aicad.analysis.store`), None
  without a disk cache; `solves`: the analyses the run's selected checks solve (an analysis kit's `Solver`
  declarations), `(node, declaration, solve)` each, solved before the checks spread (`kernel.measure.run`), whose
  facets the existing checks read (`cables_ok`'s cable temperature).
- Its level (check levels, `aicad.levels`): `level`, the run's; `named`, `--only`'s test of a label (a check whose
  lightest form is above the level runs at it when named); `forms`, the form each kept declaration is measured at
  (`form_of`), which measurers read through `MeasureCall.level`.
- What the run reports back to its caller: `above` (check levels: each form of a declared check this run's level
  does not measure that a heavier one would, an `Above` each) and `overlap_checks` (its `no_interference` and
  `threads_mate` declarations, by which `parts-overlap` then reads its findings again), `mates` (the pairs its `threads_mate` checks measure, whose
  `thread-engagement` is theirs) and `flat` (the boards its `wood.movement_ok` checks name, which
  `wood-cup` then leaves alone: their holders hold them flat), each None when the caller asked for none.

Outside a run `current()` is None, and every reader computes afresh. Pure Python: never imports OCP or the
kernel."""
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kits import solver_for
from aicad.levels import form_at, lowest
from aicad.core.situation import SERVICE
from aicad.run_context import active_case
from aicad.run_context import check_run as _RUN


@dataclass(eq=False)
class CheckRun:
    units: dict = field(default_factory=dict)
    views: dict = field(default_factory=dict)
    memo: dict = field(default_factory=dict)
    graphs: dict = field(default_factory=dict)
    plans: dict = field(default_factory=dict)
    facts: dict = field(default_factory=dict)
    circuits: dict = field(default_factory=dict)
    landings: dict = field(default_factory=dict)
    nets: dict = field(default_factory=dict)
    backbone: dict = field(default_factory=dict)
    loops: dict = field(default_factory=dict)
    records: dict = field(default_factory=dict)
    mass: object = None
    facets: object = None  # P4: the run's facet store (`aicad.analysis.store.FacetStore`), or None for none
    solves: list = field(default_factory=list)  # P4: the analyses this run solves, `(node, decl, solve)` each
    meshes: dict = field(default_factory=dict)  # a part's path -> how fine a mesh each declared check needs of it
    level: str = "fast"
    named: object = None  # `CheckFilter.names`, or None
    forms: dict = field(default_factory=dict)  # id(declaration) -> the form it is measured at
    above: list | None = None
    overlap_checks: list | None = None
    mates: list | None = None
    flat: list | None = None
    ported: list | None = None  # the ports the declared checks read (`Declaration.ports_read`): `unused-port`'s

    def form_of(self, decl):
        """The form this run measures `decl` at: as chosen when it was kept, else its form at the run's level, else
        (named, or measured through another check: `MeasureCall.again`) its lightest."""
        got = self.forms.get(id(decl))
        return got if got is not None else form_at(decl, self.level) or lowest(decl)


@dataclass(frozen=True)
class Above:
    """One form of a declared check that the run's level leaves to a heavier one (check levels spec §5): the `level`
    that would measure it, the `form` it would measure it at, the checking part's `path`, the check's `label`, and
    `keys`, its check-cache keys at that form then at each heavier one (none for a check the cache does not key):
    the build reads them for its state, current, out of date or never run (`aicad._build.BuildResult.above`).
    `own` is the same check's keys at the form the run measured it at then at each heavier one (none when the run
    left it out): the stored result its own row used is the first held, so a form above that resolves to it is not
    counted twice (`aicad.build_levels.resolved_above`). `unkeyed`: the run had a check cache and it keys no result
    of this check (an analysis kit's, `keyed = False`, or one it cannot key): never current, its state is its own,
    not cached. `analysis`: an analysis kit's (`Declaration.analysis`), which `aicad analyse` runs too. `held`: the
    run would have measured this form, but the check of this label, of a lighter stage, failed first."""

    level: str
    form: str
    path: str
    label: str
    keys: tuple = ()
    own: tuple = ()
    unkeyed: bool = False
    analysis: bool = False
    held: str | None = None

    def to_list(self) -> list:
        return [self.level, self.form, self.path, self.label, list(self.keys), list(self.own), self.unkeyed,
                self.analysis, self.held]

    @classmethod
    def of(cls, item) -> "Above | None":
        try:
            level, form, path, label, keys, own, unkeyed, analysis, held = item
            if all(isinstance(x, str) for x in (level, form, path, label, *keys, *own)) \
                    and isinstance(unkeyed, bool) and isinstance(analysis, bool) \
                    and (held is None or isinstance(held, str)):
                return cls(level, form, path, label, tuple(keys), tuple(own), unkeyed, analysis, held)
        except (TypeError, ValueError):
            pass
        return None


def current() -> CheckRun | None:
    """The run being measured, or None outside one."""
    return _RUN.get()


def memo(name: str) -> dict | None:
    """The current run's memo `name` (a `CheckRun` field), or None outside a run: compute afresh."""
    run = _RUN.get()
    return None if run is None else getattr(run, name)


@contextmanager
def running(run: CheckRun) -> Iterator[CheckRun]:
    """`run` installed as the current run for the block, then the one before it again."""
    token = _RUN.set(run)
    try:
        yield run
    finally:
        _RUN.reset(token)


def _writes(decl, facet: str) -> bool:
    """Whether `decl` (a requested analysis; None: any) solves `facet` (its kit's `Solver.writes`)."""
    if decl is None:
        return True
    solver = solver_for(decl)
    return solver is not None and facet in solver.writes


def _serving() -> list:
    """The run's requested analyses, which say how a design serves: none outside a run, or in a case of anything else
    (`Case.during`: a part is cut at the shop's temperature, whatever it runs at)."""
    run, case = _RUN.get(), active_case.get()
    return [] if run is None or (case is not None and case.during != SERVICE) else run.solves


def covering(path: str, facet: str) -> tuple | None:
    """The nearest `(node, declaration, solve)` of this run's requested analyses (`CheckRun.solves`, P4) that solves
    `facet` and whose scope holds `path` (or is it: a facet of the checking assembly itself), else None (and outside
    a run). Of several on one assembly, the one that has a value there; `facet-two-writers` where two do (#289): two
    situations of one design are two sims."""
    found: list = []
    for solve in _serving():
        scope = solve[0].part.path
        if (path == scope or path.startswith(scope + ".")) and _writes(solve[1], facet):
            near = len(found[0][0].part.path) if found else -1
            if len(scope) >= near:
                found = [*found, solve] if len(scope) == near else [solve]
    if len(found) < 2:
        return found[0] if found else None
    having = [s for s in found if any(k.path == path for k in s[2]()[facet].values)]
    if len(having) > 1:
        a, b = having[:2]
        raise AnalysisError(f"{facet} of {path}: {a[1].label} and {b[1].label} both solve it, so what else reads it can't "
                            f"tell which: keep one, and make each situation a Sim in sims() (aicad help sims)",
                            path=path, source=b[1].source, code="facet-two-writers")
    return having[0] if having else found[0]


def solved_near(path: str, facet: str) -> tuple | None:
    """A `(node, declaration, solve)` of this run's requested analyses that solves `facet` on a scope holding `path`,
    held by it, or it: what a check that reads `facet` of any part under its checking assembly `path` may read
    (`Declaration.facet_reads`' `(facet, None)`), else None."""
    for solve in _serving():
        scope = solve[0].part.path
        near = path == scope or path.startswith(scope + ".") or scope.startswith(path + ".")
        if near and _writes(solve[1], facet):
            return solve
    return None


def solved_scope(part, facet: str) -> str | None:
    """The path of the requested analysis whose scope holds `part` in this run and solves its `facet` (P4), else
    None: a check that reads the facet then reads the solved one, and is not kept by the check cache, whose key sees
    only its own subtree. An analysis that refuses counts (its readers refuse too); one that holds no value of
    `facet` for `part` does not (its readers read their fallback)."""
    found = covering(part.path, facet)
    if found is None:
        return None
    try:
        solved = found[2]()[facet]
    except (Exception, SystemExit):  # builtin-ok: a refusing analysis refuses its readers, never kept
        return found[0].part.path
    return found[0].part.path if any(k.path == part.path for k in solved.values) else None
