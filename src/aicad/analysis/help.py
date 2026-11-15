"""`aicad help analyses` (analysis layer spec §2.7): the facet registry, the plugins and their reads and writes, the
checks that read facets, and how an analysis is asked for. Made from the registry (`FACETS`, `FALLBACKS`,
`READERS`), so the page and the code are one list (tests/analysis/test_p1_help.py).

Pure Python: never imports OCP or `aicad.kernel`."""
import textwrap

from aicad.analysis.electrics import ELECTRICS
from aicad.analysis.facets import FACETS, READERS
from aicad.analysis.fallbacks import FALLBACKS
from aicad.analysis.thermal_data import FREE_AIR_H, METAL_H_C, PLASTIC_H_C, UNKNOWN_H_C
from aicad.analysis.thermal_network import ThermalNetwork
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
    for cls in (*FALLBACKS.values(), *ELECTRICS.values()):
        lines.append(f"  {_plugin_line(cls)} (a fallback)")
    lines.append(f"  {_plugin_line(ThermalNetwork)} (asked for: yield thermal.network(...); aicad help thermal)")
    lines += ["", "Checks that read facets:"]
    for r in READERS:
        lines.append(f"  {r.check}: {', '.join(r.facets)}")
        lines += _wrap(r.how, "    ")
    lines += ["", "Asking for an analysis: the electrics facets (current, resistance, heat) need none: the circuits",
              "write them. A thermal network is yielded from checks(): yield thermal.network(ambient=30), with",
              "thermal.source(part, W) for a heat the circuits do not give and thermal.temps_ok(part, below=) to hold a",
              "part under a limit (aicad help thermal). Analyses are deferred: aicad analyse FILE [--facet heat,temperature]",
              "[--why PATH] runs them and prints each facet as a table; aicad build --only thermal runs their checks.",
              "Without one every check reads the numbers it always read: declare service_temp = 50 (°C) on a part's",
              "class, or cables_ok(self, ambient=40).", ""]
    return "\n".join(lines)


def thermal_text() -> str:
    """`aicad help thermal`: the thermal kit (`aicad.thermal`), its figures from the registry's tables."""
    def fig(f, unit=" W/m²K") -> str:
        return f"{f.nominal:g}{unit} ({f.low:g} to {f.high:g}; {f.source.title})"

    lines = [
        "aicad help thermal: heat and temperature from the model (the analysis layer, steps P2-P3)",
        "",
        "    from aicad import thermal, W",
        "    def checks(self):",
        "        yield thermal.source(self.drv_x, 4 * W)          # a heat the circuits do not give (a record, as buy)",
        "        yield thermal.network(ambient=30)                # the leaf parts as nodes in still room air",
        "        yield thermal.temps_ok(self.drv_x, below=70)     # °C over its band: pass / too-hot / warn",
        "",
        "heat[part] (W) comes from the circuits (electrics.losses): each cable's I²R at 20°C (one loop, out and back,",
        "IEC 60228 class 5 over its length: the length it comes in, else as drawn), each pass-through's (1 - η)/η x its",
        "output (a supply's catalogue efficiency, or Power.into(efficiency=)), plus thermal.source(part, W). A part that",
        "draws power with no loss figure (a motor, a driver set by share=) has none: missing-input names it and the",
        "thermal.source line that states it; so does a supply with a load on its output that has no figure (its",
        "output, so its loss, is not known). thermal.source is read from every checks() in the model: an enclosing",
        "assembly may state a sub-assembly's part's heat; two lines for one part add up and warn heat-stated-twice.",
        "aicad analyse FILE --facet heat lists every part's, and what is missing.",
        "",
        "thermal.network(ambient=25, convection=thermal.FREE_AIR): one isothermal node per leaf part with a body, plus",
        "the ambient. Contacts (the connection graph's planar patches) conduct h_c x area; each part sheds (h + 4εσT³)",
        "x its exposed area (its surface less its contacts) to the ambient: radiation linearised at the ambient, so a",
        "large rise errs high. A group of parts with no exposed surface and no contact out sits at the ambient (with",
        "no heat) or is missing-input (with some). G·T = q + g·T_amb solved; the band is each temperature's least and",
        "most over h and every emissivity at their ends (each temperature is monotone in them) and each joint family's",
        "contact conductance at 5 points across its band (one value per family, its joints together: a better joint",
        "cools one side and warms the other, so the ends alone are not enough). A joint whose own conductance strays",
        "from its family's is not covered. The figures:",
        f"  convection (thermal.FREE_AIR): {fig(FREE_AIR_H)}",
        f"  contact, metal to metal: {fig(METAL_H_C)}",
        f"  contact, either a polymer: {fig(PLASTIC_H_C)}",
        f"  contact, a material aicad has no conductivity for: {fig(UNKNOWN_H_C)}",
        "  emissivity by material (aicad.analysis.thermal_data): bare aluminium 0.09 (0.03 to 0.2), an extrusion",
        "  (anodised) 0.9 (0.8 to 0.9), steel 0.4 (0.1 to 0.9, its finish unknown), polymers 0.9 (0.85 to 0.95);",
        "  declare emissivity = 0.9 on a part's class to fix it (an anodised plate, a painted case).",
        "Its own fan, an enclosure's inside air and conduction along a long part are not modelled: a part whose Biot",
        "number h·(V/A)/k is over 0.1 is named (its far side runs hotter than its node). thermal.convection(h, low,",
        "high) gives your own coefficient (a fan's draught, a measured one). Temperatures are °C, rises K.",
        "",
        "thermal.temps_ok(part, below=): each part of part (itself, or each below it) against below °C: pass when",
        "every band's top is under it; fail (too-hot) when any band's bottom is at or over it, naming that part; else",
        "a pass that warns temperature-band (the assumed figures decide it: narrow them, or allow('temperature-band',",
        "reason=...)). It reads the thermal.network of the same checks(); network='name' picks one of several.",
        "",
        "Analyses: aicad build declares them and runs none, nor does the fab pack or an exploded render; aicad",
        "analyse FILE runs them, applies their allows and prints the tables (--facet temperature: each node with its",
        "band; --why PATH: one part's values and what was assumed); aicad build --only thermal runs the checks and",
        "prints the same tables. Each solve is kept in the project's .aicad/facets (aicad cache lists it), keyed on",
        "what it read: a second run replays it, and so does an edit outside the network's assembly. A run that solves",
        "a network (aicad build --only thermal,cables_ok) rates each cable in cables_ok's current rule at the higher",
        "of its solved band's top and ambient=, and says which decided.",
        "A variant of a machine whose checks() yields only these keeps its own build unchanged and is what aicad",
        "analyse is pointed at.",
        "",
    ]
    return "\n".join(lines)
