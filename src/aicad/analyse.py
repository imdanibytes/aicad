"""`aicad analyse FILE [--facet heat] [--why PATH] [--all]` (analysis layer spec §2.7, steps P2-P3): the deferred
analyses of a model run, and its facets printed as short tables.

It builds the target without its checks (a cache hit after a build), then in one check run: every part's `checks()`
declared, its analyses (`thermal.network`) and their readers (`thermal.temps_ok`) measured, and the facets solved on
the same backbone, so each is solved once. The electrics facets need no asking: `current`, `resistance` and `heat`
have the circuits as their fallback writers, so `--facet heat` reads any model with cables.

Orchestration: it imports the kernel lazily (the CLI's `cmd_analyse` calls `analyse`)."""
import functools
import time
from dataclasses import dataclass, field

from aicad._build import _apply_allows, _check_warnings
from aicad.analysis.kernel.stored import facet_store_for
from aicad.check_cache import CheckStore, _Identities
from aicad.check_run import CheckRun, running
from aicad.checks import _CHECKING
from aicad.kernel.heat_reader import built_nodes
from aicad.kernel.mass import MassReader
from aicad.kernel.measure import aicad_errors_only
from aicad.kernel.measure.run import _declared, _run_declared
from aicad.kernel.thermal_reader import heat_of, network_of
from aicad.profile import using
from aicad.project import build_file, resolve_target
from aicad.thermal import NetworkAnalysis, TempsOk

FACETS = ("heat", "current", "resistance", "temperature")
SHOWN = 20  # a table's rows before it pages (--all lists them all)


@dataclass
class Analysed:
    """What `analyse` found: `results` (the analyses' and readers' `CheckResult`s), `facets` (name -> FacetValue on
    the root), `networks` (each network's path and its temperature FacetValue), `errors` (the build's error
    diagnostics), `warnings` the warnings of the passing checks that warn (`temperature-band`), each with its
    `allow()` applied, `root` the root part's path, `seconds` the analysis's wall time (the build's left out)."""

    root: str = ""
    results: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    facets: dict = field(default_factory=dict)
    networks: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    seconds: float = 0.0
    schedule: list = field(default_factory=list)
    replayed: list = field(default_factory=list)  # P4: the plugins replayed from the facet store, once per solve asked
    solved: list = field(default_factory=list)  # and those solved (and stored)


def analyse(target: str, root, *, overrides=None, cache=None, debug: bool = False) -> Analysed:
    """`target` (a part file, as the CLI takes it, relative to `root`) built and analysed: an `Analysed`."""
    result = build_file(target, overrides=overrides, root=root, cache=cache, debug=debug, checks=False)
    out = Analysed(errors=[d for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None])
    if result.built is None:
        return out
    started = time.perf_counter()
    built, profile = result.built, result.profile
    out.root = built.part.path
    # P4: a facet store as a build's, each plugin replayed where it holds its key
    facets = None if cache is None else facet_store_for(
        cache, CheckStore(cache, profile)._base, functools.partial(_Identities, profile=profile))
    with using(profile), running(CheckRun(mass=MassReader(built, profile), facets=facets)):
        for node in built_nodes(built):
            if node.part.kind == "tool":
                continue
            (declared, _), _ = _declared(node, aicad_errors_only)
            ours = [d for d in declared if isinstance(d, (NetworkAnalysis, TempsOk))]
            token = _CHECKING.set(node.part)
            try:
                for d in ours:
                    out.results.append(_run_declared(node, d, profile, aicad_errors_only, declared=declared))
                    if isinstance(d, NetworkAnalysis):
                        try:
                            out.networks.append((node.part.path, network_of(node, d, profile)["temperature"]))
                        except Exception:  # builtin-ok: its line above says why
                            pass
            finally:
                _CHECKING.reset(token)
        out.facets = heat_of(built, profile)
        out.schedule = ["electrics.current", "electrics.resistance", "electrics.losses"] + (
            ["thermal.network"] if out.networks else [])
    if facets is not None:
        out.replayed, out.solved = list(facets.replayed), list(facets.solved)
        facets.after_run()
    out.warnings = _apply_allows(built.part, _check_warnings(out.results), report_unused=False)
    out.seconds = time.perf_counter() - started
    return out


def network_tables(result, cache, *, every: bool = False) -> list:
    """The tables `aicad analyse --facet heat,temperature` prints, for a build (`result`, a `BuildResult` whose
    `--only` ran a `thermal.network`: `aicad build --only thermal`): each network that ran, its temperature table,
    then the heat table; each solve replayed from the facet store the build's run filled (P4). Empty when no network
    ran. Its own check run, not the build's: the build hands back its checks' results, not its run's memos, and the
    replay costs a store read per plugin."""
    built, profile = result.built, result.profile
    ran = {(c.path, c.name) for c in result.checks}
    if built is None or not any(name == "thermal.network" or name.startswith("thermal.network") for _, name in ran):
        return []
    facets = None if cache is None else facet_store_for(
        cache, CheckStore(cache, profile)._base, functools.partial(_Identities, profile=profile))
    lines = []
    with using(profile), running(CheckRun(mass=MassReader(built, profile), facets=facets)):
        for node in built_nodes(built):
            if node.part.kind == "tool":
                continue
            (declared, _), labels = _declared(node, aicad_errors_only)
            for d, label in zip(declared, labels):
                if not isinstance(d, NetworkAnalysis) or (node.part.path, label) not in ran:
                    continue
                token = _CHECKING.set(node.part)
                try:
                    temps = network_of(node, d, profile)["temperature"]
                except Exception:  # builtin-ok: its line in the build says why
                    continue
                finally:
                    _CHECKING.reset(token)
                lines.append(f"thermal.network on {node.part.path}:")
                lines += table_lines("temperature", temps, built.part.path, every=every, kind="part")
        try:
            lines += table_lines("heat", heat_of(built, profile)["heat"], built.part.path, every=every)
        except Exception:  # builtin-ok: a heat that refuses is the network's line's to report
            pass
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


UNITS = {"heat": "W", "current": "A", "resistance": "Ω", "temperature": "°C"}


def table_lines(name: str, fv, root: str, *, every: bool = False, kind: str | None = None) -> list:
    """`name`'s table: its non-zero values largest first (every value with `every`), then what is not known."""
    unit = UNITS.get(name, "")
    rows = [(k, v) for k, v in fv.values.items() if kind is None or k.kind == kind]
    shown = sorted(rows, key=lambda kv: (-kv[1], kv[0].path))
    zero = [kv for kv in shown if kv[1] == 0]
    if not every and name != "temperature":
        shown = [kv for kv in shown if kv[1] != 0]
    total = sum(v for _, v in rows) if name == "heat" else None
    head = f"{name}[{kind or '|'.join(sorted({k.kind for k, _ in rows}) or ['-'])}] {unit}: {len(rows)} known"
    if fv.missing:
        head += f", {len(fv.missing)} not known"
    if total is not None:
        head += f", {total:.4g}W in all"
    if zero and not every and name != "temperature":
        head += f" ({len(zero)} at 0: --all lists them)"
    lines = [head]
    width = max([len(_rel(root, k.path)) for k, _ in shown[:SHOWN if not every else None]] + [8])
    for k, v in shown[:None if every else SHOWN]:
        band = fv.bands.get(k)
        value = f"{v:.4g}" if band is None else f"{v:.1f} ({band[0]:.1f} to {band[1]:.1f})"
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
    facets = dict(out.facets)
    for scope, temps in out.networks:
        facets[f"temperature (thermal.network on {_rel(out.root, scope) or scope})"] = temps
    for name, fv in facets.items():
        for k in sorted(set(fv.values) | set(fv.missing)):
            if k.path != full:
                continue
            found = True
            if k in fv.values:
                band = fv.bands.get(k)
                said = "" if band is None else f" ({band[0]:.2f} to {band[1]:.2f})"
                lines.append(f"  {name}[{k.kind}] = {fv.values[k]:.4g}{said}: {fv.origins.get(k, fv.writer)}")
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


def text_lines(out: Analysed, facets=(), *, every: bool = False, why: str | None = None) -> list:
    lines = []
    for e in out.errors:
        lines.append(f"error {e.code}: {e.message}")
    if not out.root:
        return lines
    asked = list(facets) or ["heat"]
    lines.append(f"analysed {out.root} in {out.seconds:.1f}s: {' -> '.join(out.schedule)} (in dependency order; "
                 f"no coupling groups; {_replay_text(out)})")
    for name in asked:
        if name == "temperature":
            if not out.networks:
                lines.append("temperature: no thermal.network in any checks(): yield thermal.network(ambient=30) "
                             "(aicad help thermal)")
            for scope, temps in out.networks:
                lines.append(f"thermal.network on {scope}:")
                lines += table_lines("temperature", temps, out.root, every=every, kind="part")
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


def to_dict(out: Analysed) -> dict:
    def facet(fv) -> dict:
        return {"writer": fv.writer,
                "values": {k.path + ("" if k.kind == "part" else f"#{k.kind}"): v for k, v in fv.values.items()},
                "bands": {k.path: list(b) for k, b in fv.bands.items()},
                "origins": {k.path: str(o) for k, o in fv.origins.items()},
                "missing": {k.path: m for k, m in fv.missing.items()},
                "assumed": [{"name": a.name, "value": str(a.value), "provenance": a.provenance,
                             "source": str(a.source)} for a in fv.assumed]}

    return {"schema": 1, "root": out.root, "seconds": round(out.seconds, 3), "schedule": out.schedule,
            "replayed": sorted(set(out.replayed)), "solved": sorted(set(out.solved)),
            "facets": {n: facet(fv) for n, fv in out.facets.items()},
            "networks": [{"scope": s, "temperature": facet(t)} for s, t in out.networks],
            "checks": [r.to_dict() for r in out.results],
            "warnings": [w.to_dict() for w in out.warnings],
            "errors": [{"code": e.code, "message": e.message} for e in out.errors]}
