"""The electrics kit's `resistance(at=)` (analysis layer spec §2.4, step P7): its plugin on a subtree and its line.

- `resistance_plugin(node, decl, profile, backbone)`: the kit's `Solver.plugin` (`electrics.hot_resistance`); the
  core solves it, composing a `thermal.network` of the same checks() where one is declared: the network reads `heat`,
  whose fallback reads `resistance`, which this writes from the `temperature` the network solves: one coupling group.
- `measure_resistance`: its line: how many cables, the warmest, and the coupling group's sweeps where it was one."""
from aicad.analysis.kernel.compose import solved
from aicad.checks import PASS
from aicad.kernel.measure.base import _result
from aicad.kits.electrics_facets import HotResistance


def resistance_plugin(node, decl, profile, backbone) -> HotResistance:
    """`decl`'s (a `resistance(at=)`) plugin: `electrics.hot_resistance`."""
    return HotResistance(at=decl.at, source=decl.source)


def _rel(node, path: str) -> str:
    base = node.part.path + "."
    return path[len(base):] if path.startswith(base) else path


def measure_resistance(node, decl, call):
    found = solved(node, decl, call)
    res = found["resistance"]
    cables = {k: v for k, v in res.values.items() if k.path == node.part.path or k.path.startswith(node.part.path + ".")}
    if not cables:
        return _result(node, decl, PASS, "no cable below it has a resistance (no core section, or no length)",
                       inputs=tuple(res.assumed))
    rises = sorted(cables, key=lambda k: (-cables[k], k.path))
    worst = rises[0]
    where = res.origins.get(worst, "")
    at = where.rsplit("; ", 1)[-1].split(":")[0] if "; " in where else ""
    coupled = next((i.value for i in res.assumed if i.name == "coupled"), None)
    how = f"; coupled: {coupled}" if coupled else ""
    msg = (f"{len(cables)} cable(s); the largest loop {_rel(node, worst.path)} {cables[worst]:.4g}Ω {at}{how}")
    return _result(node, decl, PASS, msg, inputs=tuple(res.assumed))
