"""`aicad help analyses` (analysis layer spec §2.7): the facet registry, the plugins and their reads and writes, the
checks that read facets, and how an analysis is asked for. Made from the registry (`FACETS`, `FALLBACKS`,
`READERS`), so the page and the code are one list (tests/analysis/test_p1_help.py).

Pure Python: never imports OCP or `aicad.kernel`."""
import textwrap

from aicad.analysis.facets import FACETS, READERS
from aicad.analysis.fallbacks import FALLBACKS
from aicad.analysis.plugin import read_name


def _wrap(text: str, indent: str = "  ") -> list:
    return textwrap.wrap(text, 116, initial_indent=indent, subsequent_indent=indent + "  ")


def _plugin_line(p) -> str:
    reads = ", ".join(read_name(r) for r in p.reads) or "nothing"
    return f"{p.name} (v{p.version}): reads {reads}; writes {', '.join(p.writes)}"


def analyses_text() -> str:
    """The page."""
    lines = [
        "aicad help analyses: facets, the plugins that write them, and the checks that read them",
        "",
        "A facet is a named value per entity, in one unit (temperature[part] in °C). Each facet has one writer in a run:",
        "an analysis you ask for, else its fallback, the number aicad read before (a part's service_temp, cables_ok's",
        "ambient=). Analyses declare what they read and write and run in dependency order (ties by name); a loop is",
        "refused (analysis-loop) unless declared Coupled(facet, why=); two writers of one facet are refused",
        "(facet-two-writers); a plugin reading a facet it did not declare is refused (undeclared-read).",
        "",
        "Facets (name[per]  unit  mapping  fallback):",
    ]
    for f in FACETS.values():
        lines.append(f"  {f.name}[{'|'.join(f.per)}]  {f.unit}  {f.mapping}  {f.fallback or 'none: missing-input'}")
        lines += _wrap(f.means, "    ")
    lines += ["", "Plugins:"]
    for cls in FALLBACKS.values():
        lines.append(f"  {_plugin_line(cls)} (a fallback)")
    lines += ["", "Checks that read facets:"]
    for r in READERS:
        lines.append(f"  {r.check}: {', '.join(r.facets)}")
        lines += _wrap(r.how, "    ")
    lines += ["", "Asking for an analysis: none ships yet beyond the fallbacks, so every check reads the numbers it",
              "always read: declare service_temp = 50 (°C) on a part's class, or cables_ok(self, ambient=40). The thermal,",
              "growth and RF analyses come as plugins yielded from checks() (analysis layer spec, steps P2-P8).", ""]
    return "\n".join(lines)
