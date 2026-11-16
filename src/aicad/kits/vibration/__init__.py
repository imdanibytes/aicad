"""The vibration kit (analysis layer spec §4 P8, the kit contract §2.8): an assembly's first mode as a facet.

    from aicad import Hz, N, mm, structure
    from aicad.kits import vibration
    def checks(self):
        arm = structure.stiffness_ok(self.arm.end, self.base, load=10 * N, within=0.1 * mm)
        yield arm
        yield vibration.modes(of=arm)                    # first_mode[structure] from the check's loop
        yield vibration.mode_ok(at_least=30 * Hz)        # the first mode over a floor

- `first_mode[structure]` (Hz): the first mode of a stiffness check's loop (`structure.stiffness_ok`, or a kit's
  check built on it), R3's lumped model exactly as that check's "first mode" lines read it
  (`structure.kernel.stiffness_report.first_modes`): each load direction at its worst pose, the masses from the
  kernel's mass properties, the structure held at its feet. The structure's mode is the lowest of them, its band
  (the least Dunkerley lower bound, the least Rayleigh upper bound) the bounds on that lowest. The entity is the
  checking assembly itself (`EntityKey("structure", path)`).
- It reads `modulus` by facet name: the loop's members read their E through `backbone_reader.facet`, and the solve
  runs with exactly the `modulus` this solve composes (the core's `structure.data` fallback, or an analysis of the
  same checks() that writes `modulus`), so a hot modulus lowers the mode.
- `vibration.mode_ok(at_least=)`: the lumped first mode over a floor, `mode-too-low` under it.

Deferred, as every analysis: `aicad analyse FILE` or `aicad build --only vibration` runs it; a plain build never
does. Pure Python here; the kernel side is `aicad.kits.vibration.kernel.modes_reader`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import Facet, Reader
from aicad.analysis.kits import (
    AnalysisKit,
    Code,
    Solver,
    Table,
    Topic,
    register,
    solver_for,
)
from aicad.analysis.plugin import FacetValue
from aicad.checks import Declaration, Input, Measured
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source
from aicad.structure.stiffness import StiffnessOk

_KERNEL = "aicad.kits.vibration.kernel.modes_reader"
KIND = "structure"


def structure_key(path: str) -> EntityKey:
    """The entity `first_mode` is per: the checking assembly at `path`."""
    return EntityKey(KIND, path)


@dataclass(frozen=True)
class ModesSolve:
    """`vibration.modes`' plugin: `first_mode[structure]` at `scope` from the view `vibration_modes:<scope>:<of>`
    (each load direction's first mode of the loop of the check labelled `of`, as rows `(way, pose, kind, dunkerley,
    lumped, rayleigh, words, ground)`, or one row `("refused", message, code)`), reading `modulus` (the view's loop
    was solved on it). Pure: the lowest direction's mode, its band the bounds on that lowest."""

    scope: str
    of: str
    source: str | None = None
    name: ClassVar[str] = "vibration.modes"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("modulus",)
    writes: ClassVar[tuple] = ("first_mode",)

    @property
    def views(self) -> tuple:
        return (view_name(self.scope, self.of),)

    def solve(self, view) -> dict:
        moduli = view.read("modulus")
        key = structure_key(self.scope)
        rows = view.attribute(view_name(self.scope, self.of)).get(key, ((), ""))[0]
        values, origins, bands, missing = {}, {}, {}, {}
        got = lowest(rows)
        if isinstance(got, str):
            missing[key] = f"first_mode[{self.scope}]: {self.of}'s loop {got}"
        else:
            row, low, high = got
            values[key], bands[key] = row[4], (low, high)
            origins[key] = f"{self.name}: {self.of}'s loop, {row[0]} at {row[1]}"
        ground = got[0][7] if not isinstance(got, str) else ""
        assumed = (Input("first mode's loop", self.of, "derived", "R3's lumped model of the check's loop, each "
                         "direction at its worst pose (structure.kernel.stiffness_report.first_modes)"),
                   *((Input("first mode's ground", ground, "derived", "where the bench holds the structure"),)
                     if ground else ()),
                   *moduli.assumed)
        return {"first_mode": FacetValue(values, self.name, origins, assumed, missing=missing, bands=bands)}


def view_name(scope: str, of: str) -> str:
    return f"vibration_modes:{scope}:{of}"


def lowest(rows) -> tuple | str:
    """`(row, low, high)`: the direction row with the lowest lumped mode, `low` the least Dunkerley bound and `high`
    the least Rayleigh bound over the rows (bounds on the lowest mode: each direction's Dunkerley bounds its own mode
    below, each Rayleigh above); a 0Hz row (a mass nothing holds that way) is that lowest, at (0, 0). Else why there
    is none: words (a refused loop, a direction it can't read, no mass on the loop)."""
    rows = tuple(rows)
    if len(rows) == 1 and rows[0][0] == "refused":
        return f"can't be read: {rows[0][1]}"
    if not rows:
        return ("gives no first mode: no mass on it (no part but the work, nothing a slide carries), or no "
                "direction whose static shape it reads")
    zero = [r for r in rows if r[2] == "zero"]
    if zero:  # 0Hz is the lowest, whatever a direction it can't read would give
        return zero[0], 0.0, 0.0
    unknown = [r for r in rows if r[2] == "unknown"]
    if unknown:
        r = unknown[0]
        return f"can't tell its first mode {r[0]} at {r[1]}: {r[6]}"
    best = min(rows, key=lambda r: (r[4], r[0]))
    return best, min(r[3] for r in rows), min(r[5] for r in rows)


def _hz(value, where: str, source: str) -> float:
    if isinstance(value, Quantity) and value.dim == "frequency":
        hz = value.value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        hz = float(value)
    else:
        raise ModelError(f"{where} takes a frequency, 30 * Hz (or a plain number of Hz), got {value_text(value)}",
                         code="bad-check-args", source=source)
    if not hz >= 0 or hz == float("inf"):
        raise ModelError(f"{where} takes a frequency of 0Hz or more, got {hz:g}Hz", code="bad-check-args",
                         source=source)
    return float(hz)


@dataclass(frozen=True, eq=False)
class ModesAnalysis(Declaration):
    """`vibration.modes(of=)`'s declaration: `first_mode[structure]` of the checking assembly from the loop of `of` (a
    stiffness check's declaration of the same checks(), or its name; None: the only one), with `modulus`
    from `modulus=` (the name of the analysis of the same checks() that writes it, where several do). Deferred and
    unkept by the check cache: its loop's key would have to see what the stiffness check's sees, and the facet
    store keys its solve on the loop's modes by value."""

    measured_by = Measured(f"{_KERNEL}:measure_modes")

    of: object = None
    modulus: str | None = None
    deferred = True
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "vibration.modes"

    def depends_on(self, declared: list) -> list:
        """The stiffness check it reads (and what that reads: its `screw_fits` torques) and the analysis of the same
        checks() that writes `modulus` (`modulus=` names it), so the run solves that first and the loop reads it."""
        try:
            of = stiffness_of(self, declared)
        except ModelError:
            of = None
        found = [] if of is None else [of, *of.depends_on(declared)]
        return found + modulus_writers(self, declared)


def stiffness_of(decl: ModesAnalysis, declared) -> StiffnessOk:
    """The stiffness check (a `StiffnessOk`) of `declared` whose loop `decl` reads: `of` itself, the one named
    `of`, else the only one; refused (`bad-check-args`) where there is none or several and nothing says which."""
    loops = [d for d in declared if isinstance(d, StiffnessOk)]
    owner = f"{decl.label}'s checks()"
    if isinstance(decl.of, StiffnessOk):
        if any(d is decl.of for d in loops):
            return decl.of
        raise ModelError(f"{decl.label}(of=) names {decl.of.label}, which its checks() does not yield: yield it "
                         f"too (arm = structure.stiffness_ok(...); yield arm; yield vibration.modes(of=arm))",
                         code="bad-check-args", source=decl.source)
    if decl.of is not None:
        named = [d for d in loops if d.label == decl.of]
        if len(named) == 1:
            return named[0]
        said = ", ".join(d.label for d in loops) or "none"
        raise ModelError(f"{decl.label}(of={decl.of!r}): {owner} yields {len(named) or 'no'} stiffness check"
                         f"{'s' if len(named) != 1 else ''} of that name (it yields {said}): pass the declaration "
                         f"itself, of=arm", code="bad-check-args", source=decl.source)
    if len(loops) == 1:
        return loops[0]
    if not loops:
        raise ModelError(f"{decl.label} reads a stiffness loop and {owner} yields none: yield a "
                         f"structure.stiffness_ok (or a check built on it) beside it (aicad help vibration)",
                         code="missing-input", source=decl.source)
    raise ModelError(f"{decl.label}: {owner} yields {len(loops)} stiffness checks ({', '.join(d.label for d in loops)})"
                     f": say which loop it reads, vibration.modes(of=arm)", code="bad-check-args", source=decl.source)


def modulus_writers(decl: ModesAnalysis, declared) -> list:
    """The analysis of `declared` that writes `modulus` the loop reads: the one `modulus=` names, else the only one;
    [] where none does (the core's fallback); refused where several do and `modulus=` doesn't say which (the
    composer's rule, `analysis.kernel.compose`)."""
    found = [d for d in declared if d is not decl and solver_for(d) is not None and "modulus" in solver_for(d).writes]
    if decl.modulus is not None:
        named = [d for d in found if d.label == decl.modulus]
        if not named:
            raise ModelError(f"{decl.label}(modulus={decl.modulus!r}): no analysis of that name in its checks() "
                             f"writes modulus ({', '.join(d.label for d in found) or 'none does'})",
                             code="bad-check-args", source=decl.source)
        return named[:1]
    if len(found) > 1:
        raise ModelError(f"{decl.label} reads modulus, which {len(found)} analyses of the same checks() solve "
                         f"({', '.join(d.label for d in found)}): say which, vibration.modes(modulus=\"<name>\")",
                         code="bad-check-args", source=decl.source)
    return found


@dataclass(frozen=True, eq=False)
class ModeOk(Declaration):
    """`vibration.mode_ok(at_least=, modes=)`: the checking assembly's lumped first mode at or over `at_least` Hz,
    read from this checks()' `vibration.modes` (`modes=`: the one of that name, where it declares several)."""

    measured_by = Measured(f"{_KERNEL}:measure_mode_ok")

    at_least: float = 0.0
    modes: str | None = None
    deferred = True
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "vibration.mode_ok"

    def depends_on(self, declared: list) -> list:
        return [d for d in declared if isinstance(d, ModesAnalysis) and (self.modes is None or d.label == self.modes)]


def modes(*, of=None, modulus: str | None = None, name: str | None = None) -> ModesAnalysis:
    """The first mode of this assembly, `first_mode[structure]`, from the loop of `of` (a `structure.stiffness_ok` or
    kit's check built on it, declared in the same checks(), or its name; left out: the only one), in `checks()`:
    `yield vibration.modes(of=arm)`. `modulus=` names the analysis of the same checks() that writes `modulus`
    where several do. Deferred: `aicad analyse FILE` or `aicad build --only vibration` runs it."""
    line = caller_source()
    if of is not None and not isinstance(of, (str, Declaration)):
        raise ModelError(f"vibration.modes(of=) takes a stiffness check's declaration of the same checks() (arm = "
                         f"structure.stiffness_ok(...); yield arm; yield vibration.modes(of=arm)) or its name, got "
                         f"{value_text(of)}", code="bad-check-args", source=line)
    if modulus is not None and not (isinstance(modulus, str) and modulus):
        raise ModelError(f"vibration.modes(modulus=) takes the name of an analysis of the same checks() that writes "
                         f"modulus, got {value_text(modulus)}", code="bad-check-args", source=line)
    return ModesAnalysis(of=of, modulus=modulus, name=name, source=line, function="vibration.modes")


def mode_ok(*, at_least, modes: str | None = None, name: str | None = None) -> ModeOk:
    """The checking assembly's lumped first mode at or over `at_least` (30 * Hz, or a plain number of Hz), read from
    this checks()' `vibration.modes` (`modes=`: the one of that name, where it declares several): fail
    `mode-too-low` under it, naming the direction and pose."""
    line = caller_source()
    if modes is not None and not (isinstance(modes, str) and modes):
        raise ModelError(f"vibration.mode_ok(modes=) takes the name of a vibration.modes of the same checks(), got "
                         f"{value_text(modes)}", code="bad-check-args", source=line)
    return ModeOk(at_least=_hz(at_least, "vibration.mode_ok(at_least=)", line), modes=modes, name=name, source=line,
                  function="vibration.mode_ok")


def _cell(value, band) -> str:
    if value is None:
        return "-"
    if band is None:
        return f"{value:.3g}Hz"
    return f"{value:.3g}Hz ({band[0]:.3g} to {band[1]:.3g})"


KIT = register(AnalysisKit(
    name="vibration", module=__name__,
    summary="an assembly's first mode from a stiffness check's loop (R3's lumped model), reading modulus by facet",
    entities={KIND: f"{_KERNEL}:structures"},
    facets=(Facet("first_mode", (KIND,), "Hz",
                  means="an assembly's first natural frequency: the lowest of its stiffness loop's first modes, each "
                        "load direction at its worst pose (R3's lumped model; the band Dunkerley's and Rayleigh's "
                        "bounds)"),),
    plugins=(ModesSolve,),
    solvers=(Solver(ModesAnalysis, f"{_KERNEL}:modes_plugin", writes=("first_mode",), plugins=("vibration.modes",),
                    tables=("first_mode",), kind=KIND, json_key="modes", declared=True,
                    absent="no vibration.modes in any checks(): yield vibration.modes(of=<a stiffness check>) "
                           "(aicad help vibration)"),),
    readers=(Reader("vibration.mode_ok", (f"first_mode[{KIND}]",), "the lumped first mode over at_least="),),
    codes=(Code("mode-too-low", "vibration.mode_ok: the first mode under its floor"),),
    topic=Topic("vibration", "aicad.kits.vibration.vibration_help:vibration_text",
                "an assembly's first mode as a facet: vibration.modes, vibration.mode_ok, aicad analyse",
                "an assembly's first mode: vibration.modes from a stiffness loop, vibration.mode_ok (the text of "
                "aicad help vibration)"),
    tables=(Table("first_mode", hide_zero=False, cell=_cell),),
    asking="A first mode is yielded from checks() beside the stiffness check it reads: yield "
           "vibration.modes(of=arm), and vibration.mode_ok(at_least=30 * Hz) to hold it over a floor (aicad help "
           "vibration).",
))

__all__ = ["KIT", "ModeOk", "ModesAnalysis", "ModesSolve", "lowest", "mode_ok", "modes", "modulus_writers",
           "stiffness_of"]
