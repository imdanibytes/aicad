"""`aicad analyse FILE [--facet NAME,...] [--why PATH] [--all]` (analysis layer spec §2.7, §2.8, steps P2-P4): the
analyses (heavy checks) of a model run, and its facets printed as short tables.

It builds the target without its checks (a cache hit after a build), then in one check run: every part's `checks()`
declared, its analyses (each analysis kit's declarations, `Declaration.analysis`) measured, and the facets solved on
the same backbone, so each is solved once. What it solves and prints is the registry's (`aicad.kit`, its analysis section `aicad.analysis.kits`): each
kit's `model` (the facets every model has, needing no declaration, solved on the root), each `Solver` declaration's
facets on its own assembly, each facet's `Table`. Nothing here names a kit.

Orchestration: it imports the kernel lazily (the CLI's `cmd_analyse` calls `analyse`)."""
import functools
import math
import time
from dataclasses import dataclass, field

from aicad._build import _check_error, _check_warnings
from aicad.allows import apply_allows
from aicad.analysis.facets import FACETS, shape_of
from aicad.analysis.kernel.compose import solve
from aicad.analysis.kernel.stored import facet_store_for
from aicad.analysis.kernel.subtree import built_nodes
from aicad.analysis.kits import solver_for, solvers, tables
from aicad.check_cache import CheckStore, _Identities
from aicad.check_run import CheckRun, running
from aicad.checks import _CHECKING
from aicad.errors import AicadError
from aicad.kernel.mass import MassReader
from aicad.kernel.measure.run import _declared, _run_declared, refused_checks
from aicad.kit import every_kit, function, kits
from aicad.profile import using
from aicad.project import build_file, resolve_target

SHOWN = 20  # a table's rows before it pages (--all lists them all)


@dataclass(frozen=True)
class Scoped:
    """One solver declaration's solve (a kit's `Solver`): its assembly's path `scope`, the declaration `decl`, its
    `solver` and the `facets` it solved (name -> FacetValue)."""

    scope: str
    decl: object
    solver: object
    facets: dict

    @property
    def said(self) -> str:
        """How its tables name it: the function that declared it (`<kit>.<analysis>`), else its label."""
        return self.decl.function or self.decl.label


@dataclass
class Analysed:
    """What `analyse` found: `results` (the analyses' and readers' `CheckResult`s), `facets` (name -> FacetValue on
    the root: each kit's `model`), `scoped` (each solver declaration's `Scoped` solve), `errors` (the build's error
    diagnostics), `warnings` the warnings of the passing checks that warn, each with its `allow()` applied, `root`
    the root part's path, `seconds` the analysis's wall time and `cpu` its CPU time (this process's, all threads; the
    build's left out)."""

    root: str = ""
    results: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    facets: dict = field(default_factory=dict)
    scoped: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    seconds: float = 0.0
    cpu: float = 0.0
    schedule: list = field(default_factory=list)
    replayed: list = field(default_factory=list)  # P4: the plugins replayed from the facet store, once per solve asked
    solved: list = field(default_factory=list)  # and those solved (and stored)

    def of(self, facet: str) -> list:
        """`[(scope, FacetValue)]`: `facet` as each scoped solve that tables it gave it."""
        return [(s.scope, s.facets[facet]) for s in self.scoped if facet in s.solver.tables]


def _model_facets(built, profile) -> tuple:
    """`(every installed kit's `model` facets on the root, in kit order, the refusals of those that gave none)`: a model has them
    whichever kits it names, and one kit's refusal leaves the others'."""
    out, refused = {}, []
    for kit in every_kit():
        if kit.model is not None:
            try:
                out.update(function(kit.model)(built, profile))
            except AicadError as err:
                said = refused_checks(built.part, (str(err), err.source, err.code))
                refused += [said] if said not in refused else []  # two that read one another are refused alike
    return out, refused


def _store(cache, profile):
    """A facet store as a build's (P4), or None without a cache."""
    return None if cache is None else facet_store_for(
        cache, CheckStore(cache, profile).facet_base, functools.partial(_Identities, profile=profile))


def analyse(target: str, root, *, overrides=None, cache=None, debug: bool = False) -> Analysed:
    """`target` (a part file, as the CLI takes it, relative to `root`) built and analysed: an `Analysed`."""
    result = build_file(target, overrides=overrides, root=root, cache=cache, debug=debug, checks=False)
    out = Analysed(errors=[d for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None])
    if result.built is None:
        return out
    started, cpu = time.perf_counter(), time.process_time()
    built, profile = result.built, result.profile
    out.root = built.part.path
    facets = _store(cache, profile)  # P4: each plugin replayed where the store holds its key
    with using(profile), running(CheckRun(mass=MassReader(built, profile), facets=facets)):
        for node in built_nodes(built):
            if node.part.kind == "tool":
                continue
            (declared, error), _ = _declared(node, _check_error)
            if error is not None:  # what it had not yet declared was never solved
                out.results.append(refused_checks(node.part, error))
            ours = [d for d in declared if d.analysis]
            token = _CHECKING.set(node.part)
            try:
                for d in ours:
                    out.results.append(_run_declared(node, d, profile, _check_error, declared=declared))
                    solver = solver_for(d)
                    if solver is not None:
                        try:
                            out.scoped.append(Scoped(node.part.path, d, solver, solve(node, d, profile, declared)))
                        except Exception:  # builtin-ok: its line above says why
                            pass
            finally:
                _CHECKING.reset(token)
        out.facets, refused = _model_facets(built, profile)
        out.results += refused
        ran = {id(s.solver) for s in out.scoped}
        out.schedule = [name for kit in kits() if kit.model is not None for name in kit.plugin_names] + [
            name for _, solver in solvers() if id(solver) in ran for name in solver.plugins]
    if facets is not None:
        out.replayed, out.solved = list(facets.replayed), list(facets.solved)
        facets.after_run()
    out.warnings = apply_allows(built.part, _check_warnings(out.results), report_unused=False)
    out.seconds = time.perf_counter() - started
    out.cpu = time.process_time() - cpu
    return out


def scoped_tables(result, cache, *, every: bool = False) -> list:
    """The tables `aicad analyse` prints, for a build (`result`, a `BuildResult` whose `--only` ran a solver
    declaration: `aicad build --only <kind>`): each solver declaration that ran, its tables, then each kit's default
    `model` tables; each solve replayed from the facet store the build's run filled (P4). Empty when none ran. Its own
    check run, not the build's: the build hands back its checks' results, not its run's memos, and the replay costs a
    store read per plugin."""
    built, profile = result.built, result.profile
    ran = {(c.path, c.name) for c in result.checks}
    names = tuple(p for _, solver in solvers() for p in solver.plugins)
    if built is None or not names or not any(name.startswith(names) for _, name in ran):
        return []
    facets = _store(cache, profile)
    lines = []
    with using(profile), running(CheckRun(mass=MassReader(built, profile), facets=facets)):
        for node in built_nodes(built):
            if node.part.kind == "tool":
                continue
            (declared, _), labels = _declared(node, _check_error)
            for d, label in zip(declared, labels):
                solver = solver_for(d)
                if solver is None or (node.part.path, label) not in ran:
                    continue
                token = _CHECKING.set(node.part)
                try:
                    solved = Scoped(node.part.path, d, solver, solve(node, d, profile, declared))
                except Exception:  # builtin-ok: its line in the build says why
                    continue
                finally:
                    _CHECKING.reset(token)
                lines.append(f"{solved.said} on {node.part.path}:")
                for name in solver.tables:
                    lines += table_lines(name, solved.facets[name], built.part.path, every=every, kind=solver.kind)
        model, _ = _model_facets(built, profile)  # one that refuses is the analysis's line's to report
        for name, table in tables().items():
            if table.default and name in model:
                lines += table_lines(name, model[name], built.part.path, every=every)
    if facets is not None:
        facets.after_run()
    return lines


def resolved(target: str, root) -> tuple:
    """`(target, root)` as the CLI resolves them (`project.resolve_target`)."""
    return resolve_target(target, root)


def _short(text: str, n: int = 90) -> str:
    return text if len(text) <= n else text[:n - 3] + "..."


def _rel(root: str, path: str) -> str:
    return path[len(root) + 1:] if path.startswith(root + ".") else path


def _form(name: str):
    """`name`'s value shape (`facets.Shape`), a number's for a facet no kit has."""
    return FACETS[name].form if name in FACETS else shape_of("scalar")


def _size(v, name: str = "") -> float:
    """What a table sorts by (`Shape.magnitude`): the value, a vec3's length, a grid's largest."""
    return _form(name).magnitude(v) if name else (math.sqrt(sum(x * x for x in v)) if isinstance(v, tuple) else v)


def default_cell(v, band, name: str = "") -> str:
    """A table's value as its facet's shape prints it (`Shape.cell`): a number to four figures, or to one decimal
    with its band; a vec3 per axis, its band's ends per axis; a grid's size and range."""
    form = _form(name) if name else shape_of("vec3" if isinstance(v, tuple) else "scalar")
    return form.cell(v, band)


def table_lines(name: str, fv, root: str, *, every: bool = False, kind: str | None = None) -> list:
    """`name`'s table (its kit's `Table`): its values largest first, those at 0 left out unless `every` or its table
    keeps them, then what is not known."""
    spec = tables().get(name)
    hide = spec is None or spec.hide_zero
    cell = spec.cell if spec is not None and spec.cell is not None else _form(name).cell
    unit = FACETS[name].unit if name in FACETS else ""
    rows = [(k, v) for k, v in fv.values.items() if kind is None or k.kind == kind]
    shown = sorted(rows, key=lambda kv: (-_size(kv[1], name), kv[0].path))
    zero = [kv for kv in shown if _size(kv[1], name) == 0]
    if not every and hide:
        shown = [kv for kv in shown if _size(kv[1], name) != 0]
    total = sum(v for _, v in rows) if spec is not None and spec.total else None
    head = f"{name}[{kind or '|'.join(sorted({k.kind for k, _ in rows}) or ['-'])}] {unit}: {len(rows)} known"
    if fv.missing:
        head += f", {len(fv.missing)} not known"
    if total is not None:
        head += f", {total:.4g}{unit} in all"
    if zero and not every and hide:
        head += f" ({len(zero)} at 0: --all lists them)"
    lines = [head]
    width = max([len(_rel(root, k.path)) for k, _ in shown[:SHOWN if not every else None]] + [8])
    for k, v in shown[:None if every else SHOWN]:
        value = cell(v, fv.bands.get(k))
        lines.append(f"  {_rel(root, k.path):<{width}}  {value:>10}  {_short(str(fv.origins.get(k, fv.writer)))}")
    if not every and len(shown) > SHOWN:
        lines.append(f"  (+{len(shown) - SHOWN} more: --all)")
    if fv.missing:
        lines.append("  not known:")
        for k in sorted(fv.missing):
            lines.append(f"    {fv.missing[k]}")
    return lines


def why_lines(out: Analysed, path: str) -> list:
    """The provenance of one entity's values (`--why drv_x`): each facet's value, its origin, its band and what was
    assumed."""
    full = path if path.startswith(out.root + ".") or path == out.root else f"{out.root}.{path}"
    lines = [f"why {_rel(out.root, full)}:"]
    found = False
    facets = {name: (name, fv) for name, fv in out.facets.items()}
    for s in out.scoped:
        for name in s.solver.tables:
            facets[f"{name} ({s.said} on {_rel(out.root, s.scope) or s.scope})"] = (name, s.facets[name])
    for name, (facet, fv) in facets.items():
        for k in sorted(set(fv.values) | set(fv.missing)):
            if k.path != full:
                continue
            found = True
            if k in fv.values:
                band, v = fv.bands.get(k), fv.values[k]
                if isinstance(v, tuple):
                    said = default_cell(v, band, facet)
                else:
                    said = f"{v:.4g}" + ("" if band is None else f" ({band[0]:.4g} to {band[1]:.4g})")
                lines.append(f"  {name}[{k.kind}] = {said}: {fv.origins.get(k, fv.writer)}")
                for a in fv.assumed:
                    lines.append(f"    assumed {a.name}: {a.value} ({a.provenance}: {a.source})")
            else:
                lines.append(f"  {name}[{k.kind}]: not known: {fv.missing[k]}")
    if not found:
        lines.append(f"  no facet has a value for {path}: give its path below the root (aicad inspect lists them)")
    return lines


def _replay_text(out: Analysed) -> str:
    """What the facet store replayed: every plugin, none, or which (P4)."""
    replayed, solved = sorted(set(out.replayed)), sorted(set(out.solved))
    if not replayed and not solved:
        return "no facet store: not a project with a build cache"
    if not solved:
        return "every plugin replayed from the facet store"
    if not replayed:
        return "each plugin solved and stored in the facet store"
    return f"replayed from the facet store: {', '.join(replayed)}; solved: {', '.join(solved)}"


def _groups_text(out: Analysed) -> str:
    """The coupling groups the run solved (P7), from the "coupled" input each one's facets carry, else none."""
    said = sorted({i.value for s in out.scoped for v in s.facets.values() for i in v.assumed if i.name == "coupled"})
    return "coupling groups: " + "; ".join(said) if said else "no coupling groups"


def text_lines(out: Analysed, facets=(), *, every: bool = False, why: str | None = None) -> list:
    lines = []
    for e in out.errors:
        lines.append(f"error {e.code}: {e.message}")
    if not out.root:
        return lines
    asked = list(facets) or [name for name, t in tables().items() if t.default]
    lines.append(f"analysed {out.root} in {out.seconds:.1f}s: {' -> '.join(out.schedule)} (in dependency order; "
                 f"{_groups_text(out)}; {_replay_text(out)})")
    for name in asked:
        scoping = [solver for _, solver in solvers() if name in solver.tables]
        if scoping:
            entries = [s for s in out.scoped if name in s.solver.tables]
            if not entries:
                lines += [f"{name}: {solver.absent}" for solver in scoping]
            for s in entries:
                lines.append(f"{s.said} on {s.scope}:")
                lines += table_lines(name, s.facets[name], out.root, every=every, kind=s.solver.kind)
        elif name in out.facets:
            lines += table_lines(name, out.facets[name], out.root, every=every)
    warned = {(w.path, w.message): w for w in out.warnings}
    for r in out.results:
        w = warned.get((r.path, f"{r.name}: {r.message}"))
        said = "" if w is None else f" [warns {w.code}" + (
            f", allowed: {w.suppressed_reason}]" if w.suppressed_reason is not None else "]")
        lines.append(f"{r.status.upper()}  {r.name} ({r.path}): {r.message}" + (f" [{r.code}]" if r.code else "")
                     + said)
    if why:
        lines += why_lines(out, why)
    return lines


def _json_key(k) -> str:
    """An entity's key in `--json`: a part's path, any other's `path#kind` (`router.fan#cable`, `x.carriage.tool#port`):
    one spelling for values, bands, origins and what is missing."""
    return k.path + ("" if k.kind == "part" else f"#{k.kind}")


def to_dict(out: Analysed) -> dict:
    def facet(fv) -> dict:
        return {"writer": fv.writer,
                "values": {_json_key(k): v for k, v in fv.values.items()},
                "bands": {_json_key(k): list(b) for k, b in fv.bands.items()},
                "origins": {_json_key(k): str(o) for k, o in fv.origins.items()},
                "missing": {_json_key(k): m for k, m in fv.missing.items()},
                "assumed": [{"name": a.name, "value": str(a.value), "provenance": a.provenance,
                             "source": str(a.source)} for a in fv.assumed]}

    return {"schema": 1, "root": out.root, "seconds": round(out.seconds, 3), "schedule": out.schedule,
            "replayed": sorted(set(out.replayed)), "solved": sorted(set(out.solved)),
            "facets": {n: facet(fv) for n, fv in out.facets.items()},
            **{solver.json_key: [{"scope": s.scope, **{f: facet(s.facets[f]) for f in solver.tables}}
                                 for s in out.scoped if s.solver is solver]
               for _, solver in solvers() if solver.json_key},
            "checks": [r.to_dict() for r in out.results],
            "warnings": [w.to_dict() for w in out.warnings],
            "errors": [{"code": e.code, "message": e.message} for e in out.errors]}
