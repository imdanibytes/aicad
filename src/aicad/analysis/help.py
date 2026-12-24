"""`aicad help analyses` (analysis layer spec §2.7, §2.8): the facet registry, the plugins and their reads and writes,
the checks that read facets, the kits and how each asks for its analyses, and how a kit is added. Made from the
registry (`aicad.kit`, the analysis section `aicad.analysis.kits`: every kit's facets, fallbacks, plugins, readers, codes; its topic from its help file), so the page and the
code are one list (tests/analysis/test_help.py).

Pure Python: never imports OCP or `aicad.kernel`."""
import textwrap

from aicad.analysis.facets import FACETS, READERS
from aicad.analysis.kits import has_analysis, material_properties, tables
from aicad.analysis.plugin import read_name
from aicad.kit import every_kit
from aicad.help.kit_files import of as help_of


def _keys(kit) -> list:
    """The `[materials.<name>]` keys of `kit`'s analyses: the properties it owns or gives the built-in materials values
    of (the growth kit's expansion, the core's), each one `project.toml` takes (`material_properties`)."""
    taken = material_properties()
    given = {prop for v in kit.material_values for prop in (*v.values, *(p for _, p in v.process_values))}
    return [name for name in taken if taken[name].owner == kit.name or name in given]


def _wrap(text: str, indent: str = "  ") -> list:
    return textwrap.wrap(text, 116, initial_indent=indent, subsequent_indent=indent + "  ")


def _plugin_line(p) -> str:
    reads = ", ".join(read_name(r) for r in p.reads) or "nothing"
    return f"{p.name} (v{p.version}): reads {reads}; writes {', '.join(p.writes)}"


def _topic(kit) -> str | None:
    """The first help topic `kit` ships (`aicad.help.kit_files`), else None."""
    found = help_of(kit.module)
    return found.topics[0].name if found is not None and found.topics else None


def analyses_text() -> str:
    """The page."""
    every = [k for k in every_kit() if has_analysis(k)]
    lines = [
        "aicad help analyses: facets, the plugins that write them, and the checks that read them",
        "",
        "A facet is a named value per entity, in one unit (temperature[part] in °C). Each facet has one writer in a run:",
        "an analysis you ask for, else its fallback, the number aicad read before (a part's service_temp, cables_ok's",
        "ambient=). Analyses declare what they read and write and run in dependency order (ties by name); a loop is",
        "refused (analysis-loop) unless declared Coupled(facet, why=); two writers of one facet are refused",
        "(facet-two-writers); a plugin reading a facet it did not declare is refused (undeclared-read).",
        "A loop through a Coupled read is a coupling group, solved as one Gauss-Seidel with Aitken relaxation until",
        "each coupled value moves by no more than its facet's tol (temperature: 0.01K); one that has not converged in",
        "50 sweeps, or whose residual grows three sweeps in a row (a runaway), is refused (analysis-unconverged) and",
        "nothing reads its values. A converged group's facets carry a \"coupled\" input: the group, sweeps, residual.",
        "",
        "Facets (name[per]  unit  mapping  fallback):",
    ]
    for f in FACETS.values():
        shape = "" if f.form.name == "scalar" else f"  {f.form.name}"
        lines.append(f"  {f.name}[{'|'.join(f.per)}]  {f.unit}{shape}  {f.mapping}  {f.fallback or 'none: missing-input'}")
        lines += _wrap(f.means, "    ")
    lines += ["", "Plugins:"]
    for k in every:
        for cls in k.fallbacks:
            lines.append(f"  {_plugin_line(cls)} (a fallback)")
    for k in every:
        asked = {s.plugin for s in k.solvers if s.declaration is not None}
        ready = {p for s in k.solvers if s.declaration is None for p in s.plugins} - asked
        for cls in k.plugins:
            where = f"; aicad help {_topic(k)}" if _topic(k) else ""
            how = "stands ready: needs no asking" if cls.name in ready else f"asked for: yield {cls.name}(...)"
            lines.append(f"  {_plugin_line(cls)} ({how}{where})")
    lines += ["", "Checks that read facets:"]
    for r in READERS:
        lines.append(f"  {r.check}: {', '.join(r.facets)}")
        lines += _wrap(r.how, "    ")
    lines += ["", "Kits that analyse (each one package registering a Kit; aicad help <topic> where it has one):"]
    for k in every:
        topic = f" (aicad help {_topic(k)})" if _topic(k) else ""
        lines += _wrap(f"{k.name}{topic}: {k.summary}" + (
            f"; codes {', '.join(c.code for c in k.codes)}" if k.codes else "") + (
            f"; [materials.<name>] {', '.join(_keys(k))}" if _keys(k) else ""))
    lines += ["", "Outside programs, separate installs that calculate for a kit (its name, the command looked for, the versions",
              "tried). Without one its checks fail (program-missing) and say how to install it; an answer it did not settle on is",
              "never a pass (program-unsettled); the version that ran is in the record of the check:"]
    for k in every:
        for p in k.programs:
            lines.append(f"  {p.name} ({p.command}; {', '.join(p.tried)}), for {k.name}. {p.install}")
    asking = " ".join(k.asking for k in every if k.asking)
    lines += [""] + _wrap(f"Asking for an analysis: {asking} Analyses are heavy checks (aicad help levels): "
                          f"aicad analyse FILE [--facet {','.join(tables())}] [--why PATH] runs them and prints each "
                          f"facet as a table; aicad build --level heavy runs their checks with the rest, and aicad "
                          f"build --only <kind> alone (the kind is the first word of the "
                          f"function that declared them). Without one every check reads the numbers it always read: "
                          f"declare service_temp = 50 (°C) on a part's class, or cables_ok(self, ambient=40).", "")
    lines += [""] + _wrap(
        "Adding a kit (spec §2.8): one package, aicad/kits/<name>/, whose __init__ registers a Kit(name=, "
        "module=__name__, summary=, requires=, facets=, shapes=, entities=, fallbacks=, plugins=, views=, solvers=, "
        "readers=, codes=, properties=, tables=, asking=, programs=) with aicad.kit.register, and ships its help beside it "
        "(help.toml: its names' prefix and its topics, aicad.help.kit_files); its kernel side under "
        "aicad/kits/<name>/kernel/, named by \"module:function\" strings. A built-in kit adds one file of its own, "
        "aicad/builtin_kits/<name>.kit, naming its module; an installed package names it in the aicad.kits entry-point "
        "group; a project's kit is listed in project.toml's [project] kits. requires= names the kits it builds on, "
        "loaded first. A Solver's plugin is made by the kit and solved by the core, with the plugins of the analyses of the "
        "same checks() whose facets it reads, by name: a kit never imports another to compose. A check reads any facet with "
        "aicad.analysis.kernel.backbone_reader.facet(part or port, name) and says so with "
        "Declaration.facet_reads() -> ((facet, part or None), ...).") + [""]
    return "\n".join(lines)

