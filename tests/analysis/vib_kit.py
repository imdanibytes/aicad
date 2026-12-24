"""A vibration-shaped skeleton kit, `sk_vib` (analysis layer spec §2.8): the shape and plumbing of a modes kit, no
physics. It adds, with zero edits outside this file:

- an entity kind of its own, `sk_structure`: the checking assembly itself, at its own path;
- `sk_f1[sk_structure]` in Hz, from `sk_vib.modes()`, which reads the core's `modulus` by name (the `declared` kit's
  fallback on the subtree, or a solve of the same checks() that writes it);
- `sk_vib.hot_modulus(factor=)`: a solve that writes the core's `modulus` (each part's, scaled), which the existing
  checks read through the generic reader (`backbone_reader.facet`: `stiffness_ok`'s and `holds_ok`'s members);
- `sk_vib.f1_ok(at_least=)`: the first mode against a floor.

Not registered on import: `tests/analysis/test_skeleton_kits.py` registers it for a block."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import Facet
from aicad.analysis.kits import Code, Solver
from aicad.kit import Kit
from aicad.analysis.plugin import FacetValue
from aicad.checks import FAIL, PASS, Declaration, Measured
from aicad.errors import caller_source


@dataclass(frozen=True)
class Modes:
    """`sk_vib.modes`: f1 of `scope` from its leaves' moduli (a stand-in: √(mean E) / leaves)."""

    scope: str
    source: str | None = None
    name: ClassVar[str] = "sk_vib.modes"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("modulus",)
    writes: ClassVar[tuple] = ("sk_f1",)
    views: ClassVar[tuple] = ("leaf",)

    def solve(self, view) -> dict:
        moduli = view.read("modulus")
        leaves = sorted(view.attribute("leaf"))
        found = [moduli.values[k] for k in leaves if k in moduli.values]
        f1 = math.sqrt(sum(found) / len(found)) / len(leaves) if found else 0.0
        key = EntityKey("sk_structure", self.scope)
        return {"sk_f1": FacetValue({key: f1}, self.name, {key: self.name}, moduli.assumed,
                                    bands={key: (0.9 * f1, 1.1 * f1)})}


@dataclass(frozen=True)
class HotModulus:
    """`sk_vib.hot_modulus`: each part's modulus (the core's view) times `factor`."""

    factor: float
    source: str | None = None
    name: ClassVar[str] = "sk_vib.hot_modulus"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("modulus",)
    views: ClassVar[tuple] = ("modulus",)

    def solve(self, view) -> dict:
        values = {k: float(v) * self.factor for k, (v, _) in view.attribute("modulus").items()}
        return {"modulus": FacetValue(values, self.name, {k: f"{self.name} x{self.factor:g}" for k in values})}


@dataclass(frozen=True, eq=False)
class ModesAnalysis(Declaration):
    measured_by = Measured(f"{__name__}:measure_modes")

    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "sk_vib.modes"


@dataclass(frozen=True, eq=False)
class HotModulusAnalysis(Declaration):
    measured_by = Measured(f"{__name__}:measure_hot")

    factor: float = 1.0
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "sk_vib.hot_modulus"


@dataclass(frozen=True, eq=False)
class F1Ok(Declaration):
    measured_by = Measured(f"{__name__}:measure_f1")

    at_least: float = 0.0
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "sk_vib.f1_ok"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, ModesAnalysis)]


def modes(*, name: str | None = None) -> ModesAnalysis:
    return ModesAnalysis(name=name, source=caller_source(), function="sk_vib.modes")


def hot_modulus(*, factor: float, name: str | None = None) -> HotModulusAnalysis:
    return HotModulusAnalysis(factor=float(factor), name=name, source=caller_source(), function="sk_vib.hot_modulus")


def f1_ok(*, at_least: float, name: str | None = None) -> F1Ok:
    return F1Ok(at_least=float(at_least), name=name, source=caller_source(), function="sk_vib.f1_ok")


# --- the kernel side ----------------------------------------------------------------------------------------------


def structures(sub) -> list:
    """The entity kind `sk_structure`: the subtree's own assembly, at its own path."""
    return [EntityKey("sk_structure", sub.node.part.path)]


def modes_plugin(node, decl, profile, backbone) -> Modes:
    return Modes(node.part.path, decl.source)


def hot_plugin(node, decl, profile, backbone) -> HotModulus:
    return HotModulus(decl.factor, decl.source)


def measure_modes(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import check_result

    f1 = solved(node, decl, call)["sk_f1"]
    [(key, value)] = f1.values.items()
    return check_result(node, decl, PASS, f"f1 of {key.path} {value:.4f} Hz", inputs=tuple(f1.assumed))


def measure_hot(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import check_result

    moduli = solved(node, decl, call)["modulus"]
    return check_result(node, decl, PASS, f"{len(moduli.values)} parts' modulus x{decl.factor:g}")


def measure_f1(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import check_result

    [m] = decl.depends_on(call.declared)
    f1 = solved(node, m, call)["sk_f1"].of(EntityKey("sk_structure", node.part.path))
    if f1 < decl.at_least:
        return check_result(node, decl, FAIL, f"f1 {f1:.4f} Hz under {decl.at_least:g}", f1, decl.at_least,
                       code="sk-low-mode")
    return check_result(node, decl, PASS, f"f1 {f1:.4f} Hz", f1, decl.at_least)


KIT = Kit(
    name="sk_vib", module=__name__, summary="a vibration-shaped skeleton: an assembly's first mode",
    entities={"sk_structure": f"{__name__}:structures"},
    facets=(Facet("sk_f1", ("sk_structure",), "Hz", means="an assembly's first mode"),),
    plugins=(Modes, HotModulus),
    solvers=(Solver(ModesAnalysis, f"{__name__}:modes_plugin", writes=("sk_f1",), plugins=("sk_vib.modes",),
                    tables=("sk_f1",), kind="sk_structure", json_key="sk_modes"),
             Solver(HotModulusAnalysis, f"{__name__}:hot_plugin", writes=("modulus",),
                    plugins=("sk_vib.hot_modulus",))),
    codes=(Code("sk-low-mode", "sk_vib.f1_ok: a first mode under its floor"),),
)


class _Namespace:
    modes = staticmethod(modes)
    hot_modulus = staticmethod(hot_modulus)
    f1_ok = staticmethod(f1_ok)


sk_vib = _Namespace()
