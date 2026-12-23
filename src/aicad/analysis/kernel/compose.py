"""How the core solves a kit's declaration (analysis layer spec §2.4, §2.8): one solve on the checking assembly's
subtree (`subtree.analysis_backbone`) of the declaration's plugin and every plugin it needs, found by facet name.

- `needed(decl, declared)`: `decl` and the declarations of the same checks() whose solvers write a facet a plugin
  of them reads, transitively (a `thermal.gap_hot_ok`'s growth reads `temperature`, which the network writes), or a
  facet the fallback of one they read reads (the network reads `heat`, whose fallback reads `resistance`: P7). A
  declaration's `depends_on` narrows the choice (`network=` naming one of several); two that write one facet and no
  `depends_on` saying which is refused (`bad-check-args`). A kit never imports another to compose: facets are
  matched by name, the plugins made by each kit's `Solver.plugin`.
- `solve(node, decl, profile, declared)`: their plugins (a `Solver(declared=True)`'s maker given `declared` too),
  with every facet's fallback where no plugin writes it (`kits.default_fallbacks`), solved once per run on the
  backbone (`Backbone.solve`): facet -> `FacetValue`, the facets of every plugin solved.
- `solved(node, decl, call)`: `solve` as a check's measure function calls it (`call.declared`, `call.profile`).

Kernel side: plugins are made on the evaluated subtree."""
from dataclasses import replace

from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.subtree import analysis_backbone
from aicad.analysis.kits import default_fallbacks, solver_for
from aicad.analysis.plugin import Doubted, read_name
from aicad.check_run import memo
from aicad.kit import function
from aicad.run_context import active_case, facet_doubts


def _label(decl) -> str:
    return decl.function or decl.label


def _writer_of(facet: str, d, declared: list) -> object | None:
    """The declaration of `declared` (not `d`) whose solver writes `facet`, the one `d.depends_on` names first; None
    where none does; refused where several do and `d` does not say which."""
    named = [x for x in d.depends_on(declared) if x is not d and solver_for(x) is not None
             and facet in solver_for(x).writes]
    if named:
        return named[0]
    found = [x for x in declared if x is not d and solver_for(x) is not None and facet in solver_for(x).writes]
    if len(found) > 1:
        raise AnalysisError(f"{d.label} reads {facet}, which {len(found)} analyses of the same checks() solve "
                            f"({', '.join(x.label for x in found)}): say which it reads (name each with name=)",
                            source=d.source, code="bad-check-args")
    return found[0] if found else None


def plugins(node, decl, profile, declared, backbone) -> list:
    """`[(declaration, plugin)]`: `decl`'s plugin, then each one a plugin of them reads a facet of, once each."""
    out, seen, todo = [], set(), [decl]
    while todo:
        d = todo.pop(0)
        if id(d) in seen:
            continue
        seen.add(id(d))
        solver = solver_for(d)
        if solver is None:
            raise AnalysisError(f"{d.label} is no analysis a kit solves", source=d.source, code="bad-analysis")
        make = function(solver.plugin)
        plugin = make(node, d, profile, backbone, tuple(declared)) if solver.declared else \
            make(node, d, profile, backbone)
        out.append((d, plugin))
        written = {f for x, _ in out for f in solver_for(x).writes}
        solved_by = {f for _, p in out for f in p.writes}
        todo.extend(_writers_read(sorted({read_name(r) for r in plugin.reads}), written, solved_by, d, declared))
    return out


def _writers_read(facets: list, written: set, solved_by: set, d, declared: list) -> list:
    """The declarations `d`'s plugin needs for `facets`: each one's writer of the same checks() (none for a facet a
    solver already composed lists in its `written`), and where no plugin composed (`solved_by`) or found writes it, the
    writers of what its fallback reads, transitively (P7: a network reads `heat`, whose fallback reads `resistance`,
    which an `electrics.resistance(at="temperature")` solves), each once, in facet-name order."""
    found, seen, todo = [], set(solved_by), list(facets)
    fallbacks = default_fallbacks()
    while todo:
        f = todo.pop(0)
        if f in seen:
            continue
        seen.add(f)
        w = None if f in written else _writer_of(f, d, declared)
        if w is not None:
            found.append(w)
        elif f in fallbacks:
            todo.extend(sorted(read_name(r) for r in fallbacks[f].reads))
    return found


def needed(node, decl, profile, declared) -> list:
    """The declarations `solve` solves `decl` with: itself first."""
    return [d for d, _ in plugins(node, decl, profile, declared, analysis_backbone(node, profile))]


def standing(node):
    """`node` as it stands in the case being measured (`Case.tree`), made once a run: itself, where the case says nothing."""
    case = active_case.get()
    if case is None or case.tree is None:
        return node
    case = case.whole or case  # it stands as it does the whole time
    kept = memo("backbone")
    key = ("standing", id(case), id(node))
    if kept is None:
        return case.tree(node)
    if key not in kept:
        kept[key] = (case, node, case.tree(node))
    return kept[key][2]


def solve(node, decl, profile, declared=()) -> dict:
    """`decl` (a kit's `Solver` declaration) solved on `node`'s subtree, as it stands in the case (`standing`), with the plugins it needs (`plugins`):
    facet -> `FacetValue`."""
    declared, node = list(declared), standing(node)
    backbone = analysis_backbone(node, profile)
    found = plugins(node, decl, profile, declared, backbone)
    wanted = tuple(dict.fromkeys(f for d, _ in found for f in solver_for(d).writes))
    return backbone.solve(wanted, plugins=tuple(p for _, p in found), fallbacks=default_fallbacks())


def solved(node, decl, call) -> dict:
    """`solve` from a check's measure function (`call`: its `MeasureCall`): a value it reads that is doubted is noted."""
    return {f: v if not v.doubts else replace(v, values=Doubted(v.values, v.doubts, note_doubt))
            for f, v in solve(node, decl, call.profile, call.declared).items()}


def note_doubt(key, why: str) -> None:
    """Add a doubted value to the record of the check measuring now (`kernel.measure.run._run_declared`)."""
    read = facet_doubts.get()
    if read is not None:
        read.append((key, why))
